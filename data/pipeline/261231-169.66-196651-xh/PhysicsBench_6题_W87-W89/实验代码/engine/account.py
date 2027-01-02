"""Read only usage and session metadata. Excludes other projects and prior turns."""
from pathlib import Path
import time,datetime as dt,sys,json,csv,collections
from quota import master,root,here,logfile
from quota import manifest
start=manifest()['start_utc']
def epoch(ts):
 return dt.datetime.fromisoformat(ts.replace('Z','+00:00')).timestamp()
# A new thread may redact its launch message. Include its initialization and
# the first approval when the thread was created specifically for this run.
with logfile(master).open() as stream:
 created=json.loads(stream.readline())['timestamp']
if 0<=epoch(start)-epoch(created)<=300:
 start=created
start_epoch=epoch(start)
def write(path,header,data):
 tmp=path.with_suffix('.tmp')
 with tmp.open('w',encoding='utf-8-sig',newline='') as out:
  w=csv.writer(out);w.writerow(header.split());w.writerows(data)
 tmp.replace(path)
def account():
 end=manifest().get('end_utc','9999')
 ids={master:('全程','外层调度','本对话')};tree={};files=set()
 for ev in [*here.glob('W*/jobs/*/events.jsonl'),*here.glob('W*/invalid/*/events.jsonl')]:
  try:tid=json.loads(ev.open().readline())['thread_id']
  except Exception:continue
  assert tid not in ids
  name=ev.parent.name;stage=next(k for k in ['Control','Source','Problem','Answer','Grading','Solve','Rate'] if name.startswith(k))
  ids[tid]=(ev.parents[2].name,dict(Control='每轮主控',Source='选文',Problem='改题',Answer='参考',Grading='量表',Solve='作答',Rate=('首评' if name.startswith('Rate1') else '复评'))[stage],name)
 dirs=[root/(dt.date.fromtimestamp(start_epoch)+dt.timedelta(days=i)).strftime('%Y/%m/%d') for i in range((dt.date.today()-dt.date.fromtimestamp(start_epoch)).days+1)]
 for folder in dirs:
  for p in folder.glob('rollout-*.jsonl'):
   if p.stat().st_mtime<start_epoch:continue
   try:meta=json.loads(p.open().readline())['payload']
   except Exception:continue
   tid=meta['id']
   if meta.get('agent_path') in manifest().get('assistants',[]) and meta.get('source',{}).get('subagent',{}).get('thread_spawn',{}).get('parent_thread_id')==master:
    ids[tid]=('全程','辅助开发',meta['agent_path'])
   if tid in ids or meta.get('thread_source')=='guardian_review':files.add(p)
 files.add(logfile(master))
 seen=set();data=[]
 for file in files:
  for line in file.open():
   if '"type":"token_usage_record"' not in line or not line.endswith('\n'):continue
   x=json.loads(line)
   if x['timestamp']<start or x['timestamp']>end:continue
   d=x['payload'];rid=d.get('response_id');t=d['thread_id'];sid=d['session_id']
   if not rid or rid in seen or (t not in ids and sid not in ids):continue
   seen.add(rid)
   w,stage,k=ids[t] if t in ids else (ids[sid][0],'自动审批',ids[sid][-1])
   u=d['usage'];c=u['cached_input_tokens'];n=u['input_tokens']-c;o=u['output_tokens']
   assert n+c+o==u['total_tokens']
   data.append([w,stage,k,t,rid,x['timestamp'],c,n,o,n+o,c+n+o,u['reasoning_output_tokens']])
 data.sort(key=lambda r:r[5])
 write(here/'records/响应.csv','轮次 阶段 角色 会话 response_id UTC 缓存输入 未缓存输入 输出 未缓存加输出 含缓存总量 输出中推理',data)
 results={}
 for s in ['选文','改题','参考','量表','构造','辅助开发','作答','首评','复评','每轮主控','外层调度','自动审批','总计']:
  subset=[r for r in data if s=='总计' or r[1]==s or (s=='构造' and r[1] in ['选文','改题','参考','量表'])]
  results[s]=[len(subset)]+[sum(r[j] for r in subset) for j in range(6,12)]
 write(here/'用量.csv','环节 响应数 缓存输入 未缓存输入 输出 未缓存加输出 含缓存总量 输出中推理',[[s]+v for s,v in results.items()])
 summ=collections.Counter()
 for r in data:
  if r[1] in ['选文','改题','参考','量表']:summ[r[0]]+=r[9]
 diff={}
 for p in here.glob('W*/cost.json'):
  cost=json.loads(p.read_text());k=p.parent.name;built=sum(cost.values())-cost['Control']
  if summ[k]!=built:diff[k]=[summ[k],built]
 obj=dict(at=time.time(),from_utc=start,last_utc=data[-1][5] if data else None,totals=results,construction_diff=diff,aux=sum(i[1]=='辅助开发' for i in ids.values()),sessions=len(ids))
 (here/'records/account.json').write_text(json.dumps(obj,ensure_ascii=False,indent=1))
 print('响应去重',len(seen),'会话',len(ids),'辅助',obj['aux'],'差异',diff,'用量',{s:r[4] for s,r in list(results.items())[4:]})
 return obj
if __name__=='__main__':account()
