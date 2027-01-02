"""A two-item round. No re-submissions. All model calls use the archived isolated runner."""
from pathlib import Path
import os,sys,json,csv,shutil,subprocess as sp,hashlib,time,re,difflib,statistics as st
import numpy as np
import run,quota
from physics import ablate,body,get,put,refs,mathtext,options,disp,title,evaluate,sha,root,lib
from difficulty_screen import code
from incident import accepted
w=Path.cwd()
assert w.parent==root and re.fullmatch('W[0-9]+',w.name)
run.base=w
ib=w/'inbox';jobs=w/'jobs';base=root/'engine/base'
rule=(base/'frozen/rule.md').read_text()
def note(msg):
 print(time.strftime('%H:%M:%S'),w.name,msg,flush=True)
def save(p,s):
 if p.exists():assert p.read_text()==s,p
 else:p.write_text(s)
def command(*a):sp.run([sys.executable,*a],check=True)
def mainrole(roles):
 calls=[]
 for name,text in roles.items():
  p=ib/('Source' if name.startswith('Source') else name)
  p.mkdir(parents=True,exist_ok=True)
  if not (jobs/name/'job.json').exists():
   # Only pre-exam construction may reduce reasoning effort if the pair is near budget.
   prev=spent()
   cost=sum(v for k,v in prev.items() if k!='Control')
   short=(name.startswith(('Source','Problem','Answer')) and ((w/'invalid').exists() or cost>=42000))
   calls.append((name,p,text,'gpt-6.3-astra','medium' if short else 'high'))
 if calls:
  note(' '.join(k[0] for k in calls));run.batch(calls)
 for name in roles:
  m=get(jobs/name/'job.json')
  assert m['rc']==0 and (jobs/name/'reply.md').exists(),name
def reply(k):return (jobs/k/'reply.md').read_text().strip()
def section(k):
 s=re.split(r'(?m)^\s*(?:#+\s*)?@@([AB])\s*$',reply(k))
 assert len(s)==5 and s[1]+s[3]=='AB',(k,reply(k)[:100])
 return dict(A=s[2].strip(),B=s[4].strip())
def spent():
 count={}
 for f in [*jobs.glob('*/events.jsonl'),*(w/'invalid').glob('*/events.jsonl')]:
  n=('invalid_' if f.parent.parent.name=='invalid' else '')+f.parent.name
  if n.startswith(('Solve','Rate')):continue
  z=json.loads(f.read_text().splitlines()[-1])['usage']
  count[n]=z['input_tokens']-z['cached_input_tokens']+z['output_tokens']
 return count
def audit():
 command('../engine/audit.py')
 for j,v in get(w/'audit.json').items():assert accepted(w,j,v),(j,v['checks'],v['other_temp'])
def checkpaper(s):
 assert len(s)>1300
 assert not re.search(r'PhysicsBench|gpt-6|arxiv|http|Source[12]',s,re.I)
def choose():
 if (w/'config.json').exists():return get(w/'config.json')
 if not (w/'options.json').exists():
  allc=options(w)
  diag=[]
  for n,cfg in enumerate(allc):
   try:r=evaluate(cfg,False,False)
   except (AssertionError,ValueError):continue
   row=[]
   for t,c in cfg.items():
    d=r[t]['tests']
    row.append(f"{t} {disp(c)} 反射{c['legs']} 校准{title(c)} 中孔随动{c['old'][17]}，删三远孔单填/额外孔对单填后14量超差数 {d['drop_far_single']['count']}/{d['drop_pulse_single']['count']}")
   if all(min(d['tests'][key]['count'] for key in ['drop_far_single','drop_pulse_single'])>=5 for d in r.values()):
    diag.append([n,cfg,row])
  assert diag
  put(w/'options.json',diag)
 opt=get(w/'options.json')
 recent=[]
 for f in sorted(root.glob('W*/decision.json'),key=lambda f:int(f.parent.name[1:]))[-2:]:
  info=get(f);recent.append([f.parent.name,info['scores'],info['mean']])
 menu='\n'.join(f"{n} "+'；'.join(row) for n,cfg,row in opt)
 prompt=f"""你是本轮独立物理命题主控。只看本轮摘要，选一组两题进入双人选文。新会话，勿用工具。首行只写所选编号，另用不超过100字写出两道各自需要重点复核的不同通道和选取理由。目标是让不完整的方法无法直接完成预测，保证答案唯一和评分公平。相互作用XXZ前沿，0、1、2填同阶。每题优化旋转角以最大化两种制备未归一读数线性组合，再换扇区和相位重新优化。删项后保留一个干涉独检不保证各通道齐备。先前中间两档凭有限形式和简单置换常达44/60分，优先选无法沿用对称捷径的组合。旧卷T反向、X交叠三环曾漏单填。最近记录（四档由低到高和平均EDI）{recent}
{menu}"""
 mainrole({'Control':prompt})
 idx=int(re.search('[0-9]+',reply('Control')).group())
 cfg=next(c for n,c,row in opt if idx==n)
 put(w/'config.json',cfg)
 return cfg
split='仅最终回复交付，两题依次用独占一行 @@A 和 @@B 分隔，无代码围栏。'
probe="""不用工具。对两题分别查最短合法标准法、是否可以直接自由粒子化、部分解、单个真实干涉与所有同阶项的差别、重新优化的可信性。给一个可核算的漏项反例或量级判断。指出能否独检通过而错配未测部分，若中间水平只得到有限时式，能实际拿哪些分。每题约140字。分别给出七条假想答卷及最强未完卷的独立十项评分档码，按规则各项0/1/2。G是通用解，M是标准方法部分解，H为最强未完成解，B是可信误解，R是第一次物理纠正，D是再独立核验，修正只补证据不移除既有正确证据，S和A分别为Sol和6 Astra可行估计，禁止倒推难度。每题另起一行完全按以下格式给八串各十位数字（第二题首字换为B）：
A G=########## M=########## H=########## B=########## R=########## D=########## S=########## A=##########
整份首行单写 通过 或 退回，若实质需要修订则退回并给精确意见。单项独检不能覆盖全体通道是有意测试的物理问题，题目另外要求说明全部同阶通道，允许作答者任选真实干涉。"""
def change(who):
 m=w/'revisions.json'
 return get(m).get(who) if m.exists() else None
def apply_review(q,who):
 z=change(who)
 if not z:return
 assert z['cause'] in reply(who)
 for t in q:
  for src,dst in z.get('replace',[]):
   assert q[t].count(src)==1
   q[t]=q[t].replace(src,dst)
def assess(who):
 dest=w/('partial-'+who+'.json')
 if dest.exists():return
 s=reply(who)
 rows={}
 for t in 'AB':
  line=re.search(r'(?m)^\s*(?:题号|题)?'+t+r'[ ：:|]+G\s*[=＝].*$',s.replace('*','').replace('`',''))
  assert line,(who,t,s[:130])
  dic=dict(re.findall(r'([GMHBRDSA])\s*[=＝]\s*([012]{10})(?![0-9])',line[0]))
  assert len(dic)==8,(who,t,line[0])
  rows[t]=dict(codes=dic,points={k:float(code(v)) for k,v in dic.items()})
 if not s.strip().lstrip('*# ').startswith('通过'):
  assert change(who) and change(who)['cause'] in s,(who,'review',s[:200])
 put(dest,dict(at=time.time(),rows=rows,sha=sha(jobs/who/'reply.md')))
def both(q):
 a,b=q.values()
 aa=a.splitlines();bb=b.splitlines()
 if len(aa)!=len(bb):return '题 A\n'+a+'\n题 B\n'+b
 return '两题逐行并列，共用行适用于两题；标记 A∣ 或 B∣ 的行只适用对应题。\n'+'\n'.join(x if x==y else 'A∣'+x+'\nB∣'+y for x,y in zip(aa,bb))
def design():
 cfg=choose()
 q={t:body(c) for t,c in cfg.items()}
 src=ib/'Source';src.mkdir(exist_ok=True)
 for t,v in q.items():save(src/(t+'.txt'),v)
 abstract='\n'.join(t+' '+refs(c) for t,c in cfg.items())
 info=ablate(w,'选文')
 package=abstract+'\n'+both(q)+'\n'+rule
 mainrole({'Source1':'独立选文甲。核对各文献物理模型和制备、保序传播、余孔同阶项。'+probe+package,'Source2':'独立选文乙。重点审查循环投影、角度校准、重优化与通用解捷径，分析文献适用性。'+probe+package})
 for who in ('Source1','Source2'):assess(who);apply_review(q,who)
 p=ib/'Problem1';p.mkdir(exist_ok=True)
 for t,v in q.items():save(p/(t+'.txt'),v)
 mainrole({'Problem1':"""出题者。两题的数理定义和要求锁定。为每题写正式标题和约60字的开场白，体现两题各自的科学动机及所需判别。不能增加条件或数值，不能透露解法、论文或模型信息。你写的两段将分别与相应的完整数理题干拼合。若存在实质矛盾则写退回。不用工具。"""+split+both(q)})
 lead=section('Problem1');p=ib/'Problem2';p.mkdir(exist_ok=True)
 for t in q:
  assert '退回' not in lead[t] and len(lead[t])<330
  q[t]=t+'题　'+lead[t]+'\n'+q[t]+'\n';checkpaper(q[t])
  save(p/(t+'.txt'),q[t])
 mainrole({'Problem2':'改题后独立盲审，只看题面，核查自足、物理可行、符号和原评分。'+probe+'\n'+both(q)+rule})
 assess('Problem2')
 ans=ib/'Answer';ans.mkdir(exist_ok=True)
 for t,v in q.items():save(ans/('Q'+t+'.txt'),v)
 ablate(w,'改后')
 return cfg,q,info


def reference(cfg,q,info):
 a=ib/'Answer'; common=mathtext(cfg['A'],complex(info['A']['local']));common=common[:common.index('原设置最优角下')]
 save(a/'derivation.md',common)
 checks='\n'.join(t+' 原设置留B干涉贡献 '+z['local'] for t,z in info.items())
 inputs=both(q)+'\n'+common+'\n'+checks
 prompts={}
 for i,f in enumerate(['fourier','position'],1):
  k='Answer'+str(i);d=ib/k;d.mkdir(exist_ok=True)
  code=(lib/(f+'.py')).read_text().replace('CONFIG = {}','CONFIG = '+repr(cfg))
  assert 'CONFIG = '+repr(cfg) in code
  save(d/'check.py',code)
  names=['傅里叶系数、非正交物理积基与角谐波系数','余孔格点级数、分别正交化的积基与三角插值'][i-1]
  prompts[k]=f"""你独立负责核验参考，方法为{names}。执行且仅执行一次 python3 check.py > run.log && tail -12 run.log 。核查题面、推导、同阶完备性、角选择与日志。每题约210字，首句给出通过或退回，列主要依据、首阶、最优角、全部所求数值和误差的适用前提。0/1/delta=原工况/新工况/新减旧。数列为 F+ F- D D0 G C实 C虚 角。通用推导、数值表及对应干涉参考会接在最终参考中。切勿跨题抄错，存在实质分歧必须标出。"""+split+inputs
 mainrole(prompts)
 reports={}
 for i in (1,2):
  k='Answer'+str(i);report=section(k)
  log=jobs/k/'output/run.log'
  rows={}
  for line in log.read_text().splitlines():
   u=line.split()
   if len(u)==10 and u[0] in ('A','B') and u[1] in ('0','1','delta'):rows[u[0],u[1]]=list(map(float,u[2:]))
  for t in 'AB':
   assert '通过' in report[t][:88] and not re.search('退回|未通过|不通过|不成立|不能通过',report[t][:88]),(k,t,report[t][:136])
   data=np.array([rows[t,label] for label in ('0','1','delta')])
   assert np.allclose(info[t]['table'],data,rtol=2e-6,atol=4e-11),(k,t)
   reports[i,t]=report[t]
 for t in 'AB':
  top=w/t;d=top/'frozen';pub=top/'public'
  top.mkdir(exist_ok=True)
  if not d.exists():
   shutil.copytree(base/'frozen',d);shutil.copyfile(base/'measure.js',top/'measure.js')
  pub.mkdir(exist_ok=True)
  save(d/'question.txt',q[t])
  for name in ['question.txt','exam.txt']:save(pub/name,(d/name).read_text())
  num='\n'.join(label+' '+' '.join(f'{v:.11g}' for v in row) for label,row in zip(['原','新','差'],info[t]['table']))
  tail='\n\n## 核对表\n两工况与新减旧，列为 F₊ F₋ D D₀ G C实 C虚 γ。只评题面要求的量。\n'+num
  save(d/'reference.md',reports[1,t]+tail+'\n\n## 数值附录\n'+mathtext(cfg[t],complex(info[t]['local'])))
  detail=d/'details';detail.mkdir(exist_ok=True)
  save(detail/'second.md',reports[2,t])
  for i in (1,2):
   k='Answer'+str(i)
   for src,name in [(ib/k/'check.py',f'check{i}.py'),(jobs/k/'output/run.log',f'check{i}.log')]:
    shutil.copyfile(src,detail/name)
def criteria(q):
 info=both(q)+'\n'+rule+'\n'+'\n'.join(t+' '+(w/t/'frozen/reference.md').read_text().split('## 数值附录')[0] for t in 'AB')
 mainrole({'Grading1':"""制定证据锚点。按原十项①至⑩分别给本题评分标准，说明何为达标、实质部分进展及无效证据。不加题外门槛，不连坐，不限定唯一解法。每题约260字，不用工具。"""+split+info})
 draft=section('Grading1')
 mainrole({'Grading2':"""你是独立量表复核者。对照题面和规则核查十项证据是否公平、无隐含要求，允许等效解和部分进展。每题首行单写通过或修订或退回，次行说明原因。若要修订，在其后另起一行写定稿，然后完整提供该题修订后的十项锚点，约270字。没必要修订则只写通过及理由。存在题面本身致命问题才退回。不要工具。"""+split+info+'\n待审锚点\n'+reply('Grading1')})
 checked=section('Grading2')
 for t in 'AB':
  z=checked[t].lstrip('*# ')
  if z.startswith('通过'):last=draft[t]
  elif z.startswith('修订') and '定稿' in z:last=z.split('定稿',1)[1].strip('：: *#\n')
  else:raise ValueError((t,z[:220]))
  assert len(last)>95 and not re.search('gpt-6|PhysicsBench|arxiv|Source[12]',last,re.I)
  save(w/t/'frozen/rubric.md',last+'\n')
def freeze():
 u=spent()
 assert len([k for k in u if not k.startswith('invalid_')])==9,u
 assert sum(v for k,v in u.items() if k!='Control')<=100000,u
 audit()
 for t in 'AB':
  if not (w/t/'frozen.json').exists():command('../engine/exam.py','freeze',t)
 if not (w/'cost.json').exists():put(w/'cost.json',u)
 quota.check(w.name+'_sealed')
 note('构造完成 '+str(round((sum(u.values())-u['Control'])/2,1)))
def test():
 assert all((w/t/'frozen.json').exists() for t in 'AB')
 todo=[]
 for i in [3,2,1,0]:
  for t in 'AB':
   f=w/t/'frozen';p=w/t/'public';h=get(w/t/'frozen.json')
   assert run.hashes(f)==h['files'] and run.hashes(p)==h['public'] and set(h['public'])=={'exam.txt','question.txt'}
   m=['gpt-6-luna','gpt-6-sol','gpt-6-astra','gpt-6.3-astra'][i]
   todo.append(('Solve'+str(i)+t,p,(base/'frozen/solver.txt').read_text(),m,'medium'))
 note('四档单题作答')
 if any(not (jobs/d[0]/'job.json').exists() for d in todo):run.batch(todo)
 for name,*_ in todo:
  store=jobs/name;meta=get(store/'job.json')
  answer=store/'output/answer.txt'
  if meta['rc']:
   tail=json.loads((store/'events.jsonl').read_text().splitlines()[-1])
   assert tail['type']=='turn.failed' and 'Request blocked' in tail['error']['message'] and answer.exists() and answer.stat().st_size>0
   f=w/'incidents.json';z=get(f) if f.exists() else {}
   z[name]=dict(type='platform',rc=meta['rc'],reason=tail['error']['message'],answer_bytes=answer.stat().st_size)
   f.write_text(json.dumps(z))
  if not answer.exists() or not answer.read_text().strip():
   messages=[v['item']['text'] for v in map(json.loads,(store/'events.jsonl').open()) if v.get('item',{}).get('phase')=='final_answer']
   assert not meta['rc'] and messages and len(messages[-1])<280,(name,messages[-1][:80] if messages else '')
   d=w/name[-1]/'no_submission';d.mkdir(exist_ok=True);save(d/name[-2],messages[-1])
 audit()
 note('逐卷匿名双评')
 for t in 'AB':
  if not (w/t/'anon.json').exists():command('../engine/exam.py','rate',t)
  # Continue unstarted anonymous slots only, using their original locked packages.
  todo=[k for k in get(w/t/'anon.json') if not (jobs/k).exists()]
  if todo:
   an=get(w/t/'anon.json')
   for k in todo:
    a=an[k];assert a['g']==2
    j=next(j for j,b in an.items() if b['m']==a['m'] and b['g']==1)
    assert run.hashes(ib/j)==get(jobs/j/'job.json')['initial']
    def copied(k):
     tag=an[k]['blind'];d=ib/k
     return {str(f.relative_to(d)).replace(tag,'anon'):f.read_bytes().replace(tag.encode(),b'anon') for f in d.rglob('*') if f.is_file()}
    assert copied(k)==copied(j)
   run.batch([(k,ib/k,(base/'frozen/rater.txt').read_text(),'gpt-6.3-astra','high') for k in todo])
  for k in get(w/t/'anon.json'):
   assert get(jobs/k/'job.json')['rc']==0,k
  if not (w/t/'scores.json').exists():command('../engine/exam.py','collect',t)
  sp.run(['node',str(w/t/'measure.js')],check=True,stdout=sp.DEVNULL)
 audit()
 from verify_packs import check
 for t in 'AB':check(w/t)
 outcome=[get(w/t/'results.json')['all'] for t in 'AB']
 scores=[x['Y'] for x in outcome];ds=[x.get('d') if x['valid'] else None for x in outcome]
 clear=not any((w/t/'no_submission').exists() for t in 'AB') and not (w/'incidents.json').exists() and all((jobs/f'Solve{i}{t}/output/answer.txt').stat().st_size>=500 for t in 'AB' for i in range(4))
 avg=st.mean(ds) if None not in ds else None
 decision=dict(at=time.time(),scores=scores,edi=ds,mean=avg,clear=clear,above=sum(bool(d and d>170) for d in ds),hash={t:sha(w/t/'results.json') for t in 'AB'})
 if not (w/'decision.json').exists():put(w/'decision.json',decision)
 note('RESULT '+str([scores,ds,avg]))
if __name__=='__main__':
 if not (w/'cost.json').exists():
  cfg,q,info=design()
  reference(cfg,q,info)
  criteria(q)
  freeze()
 test()

