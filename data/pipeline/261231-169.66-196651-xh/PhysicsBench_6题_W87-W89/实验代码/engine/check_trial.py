"""Replay both policies and reconcile the response ledger. Never calls a model."""
from pathlib import Path
import csv,json,sys,collections,statistics,hashlib
from physics import root,get,sha,evaluate
sys.path.insert(0,str(root/'review'))
import flow
from incident import accepted
from direct import verify_receipt
from selection import options,passes,signal
import numpy as np
assert __debug__
models=['gpt-6-luna','gpt-6-sol','gpt-6-astra','gpt-6.3-astra']
def read(p):
 with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def write(p,rows):
 with p.open('w',encoding='utf-8-sig',newline='') as f:
  writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
def countreads(job,q):
 n=0;seen=set();repeated=0
 for event in map(json.loads,(job/'events.jsonl').open()):
  x=event.get('item',{})
  if event['type']=='item.completed' and x['type']=='command_execution':
   s=x['aggregated_output'].strip()
   if 'question.txt' in x['command'] and s and s in q:
    n+=1;repeated+=int(s in seen)
   seen.add(s)
 return n,repeated
def check():
 records=read(root/'records/响应.csv')
 assert len(records)==len({r['response_id'] for r in records})
 fees=collections.Counter()
 stages=collections.Counter()
 for r in records:
  value=int(r['未缓存加输出'])
  assert value==int(r['未缓存输入'])+int(r['输出'])
  stages[r['阶段']]+=value
  if r['阶段']!='自动审批':fees[r['轮次'],r['角色']]+=value
 sessions=set();rows=[];detail=[];scored=set()
 key=lambda c:(c['geom'],c['legs'],c['branch'])
 used={key(c) for cfg in get(root/'records/history.json').values() for c in cfg.values()}
 protocol=get(root/'records/protocol.json')
 for n in protocol['rounds']:
  w=root/f'W{n}'
  if not (w/'decision.json').exists():break
  cfg=get(w/'config.json')
  assert cfg in options(w) and sha(root/'records/screen.json')==protocol['selection_hash']
  for c in cfg.values():
   assert key(c) not in used
   used.add(key(c))
  a,b=[get(w/f'删项{s}.json') for s in ['选文','改后']]
  for obj in [a,b]:
   assert all(sha(root/path)==h for path,h in obj['hash'].items())
  assert a['result']==b['result'] and all(passes(signal(v['tests']))for v in a['result'].values())
  if '--physics' in sys.argv:
   ref=evaluate(cfg,True,True)
   for t,z in ref.items():
    y=a['result'][t]
    np.testing.assert_allclose(z['table'],y['table'],rtol=2e-6,atol=4e-11)
    for k,v in z['tests'].items():
     np.testing.assert_allclose(v['value'],y['tests'][k]['value'],rtol=2e-6,atol=4e-11)
     assert v['count']==y['tests'][k]['count']
  for job in ['Source1','Source2','Problem2']:
   assert sha(w/'jobs'/job/'reply.md')==get(w/f'partial-{job}.json')['sha']
  audit=get(w/'audit.json')
  assert set(audit)=={p.parent.name for p in w.glob('jobs/*/job.json')}
  for k,info in audit.items():
   assert info['effort']=='medium' and accepted(w,k,info) and info['thread'] not in sessions,k
   sessions.add(info['thread'])
   j=w/'jobs'/k
   x=json.loads((j/'events.jsonl').read_text().splitlines()[-1])
   if x['type']=='turn.completed':
    u=x['usage']
    assert u['input_tokens']-u['cached_input_tokens']+u['output_tokens']==fees[w.name,k],(w.name,k)
   else:assert x['type']=='turn.failed' and k.startswith('Solve')
  cost=get(w/'cost.json')
  assert len([x for x in cost if not x.startswith('invalid_')])==9
  build=sum(cost.values())-cost['Control']
  assert build<=100000 and sum(v for (wave,k),v in fees.items() if wave==w.name and k.startswith(('Source','Problem','Answer','Grading')))==build
  control=cost['Control']
  for t in 'AB':
   p=w/t;name=w.name+'/'+t
   assert get(w/'decision.json')['hash'][t]==sha(p/'results.json')
   first=get(p/'first.json');res=get(p/'results.json')
   for mode,r in [('explore',first),(protocol['mode'],res)]:
    assert r==flow.assess(p,None,None,mode=mode)
   assert first['codes']['first']==res['codes']['first']
   scored.update((w.name,k) for k in res['jobs'])
   q=(p/'public/question.txt').read_text().strip()
   flags=[];spent=[];reads=[]
   for i in range(4):
    k=f'Solve{i}{t}';j=w/'jobs'/k
    assert audit[k]['model']==models[i] and audit[k]['effort']=='medium'
    assert get(j/'job.json')['cmd'][-1]==(p/'frozen/solver.txt').read_text()
    verify_receipt(j,get(j/'job.json'))
    answer=j/'output/answer.txt'
    if i in first['skipped']:flags.append(f'{i}缺交')
    elif not answer.exists() or answer.stat().st_size<500:flags.append(f'{i}短卷')
    if get(j/'job.json')['rc']:flags.append(f'{i}平台中断')
    spent.append(fees[w.name,k]);reads.append(countreads(j,q))
   v=res['all'];init=first['all']
   rate=sum(fees[w.name,k] for k in first['jobs'])
   extra=sum(fees[w.name,k] for k in set(res['jobs'])-set(first['jobs']))
   base=(build+control)/2+sum(spent)+rate
   tests=a['result'][t]['tests']
   rows.append(dict(题号=name,首评EDI=init['d'],复评触发='second' in res['codes'],最终EDI=v['d'],严格超170=v['high'],联合达标=v['joint'],
                    Luna=v['Y'][0],Sol=v['Y'][1],Astra=v['Y'][2],强档=v['Y'][3],异常=' '.join(flags),构造=build/2,主控=control/2,
                    作答=sum(spent),首评=rate,复评=extra,探索岗位合计=base,正式岗位合计=base+extra,
                    强档重读=reads[-1][0],强档重复片段=reads[-1][1],强档作答token=spent[-1],
                    仅保留单项干涉超差数=tests['witness_only']['count']))
   for i,m in enumerate(models):
    detail.append(dict(题号=name,模型=m,首评档码=first['codes']['first'][i],
           复评档码=res['codes'].get('second',['']*4)[i],首评分=init['Y'][i],最终分=v['Y'][i],
           交卷=get(w/'jobs'/f'Solve{i}{t}'/'job.json')['delivery']['mode'],作答token=spent[i],题面回读=reads[i][0],回读同段=reads[i][1]))
  assert {k for wn,k in scored if wn==w.name}=={k for k in audit if k.startswith('Rate')}
 assert len(rows)==protocol["items"]
 write(root/'逐题结果.csv',rows);write(root/'四档作答.csv',detail)
 for row in rows:print(row['题号'],row['首评EDI'],row['最终EDI'],row['强档'],row['异常'],row['探索岗位合计'],row['复评'],row['强档重读'])
 print('verified',len(rows),len(sessions),dict(stages))
 if len(rows)==protocol['items']:
  main=sum(r['正式岗位合计'] for r in rows)
  over=stages['外层调度']+stages['自动审批']+stages['辅助开发']
  assert main+over==sum(stages.values()),(main,over,stages)
  print('overhead',over,'all',main+over)
 return rows
if __name__=='__main__':check()
