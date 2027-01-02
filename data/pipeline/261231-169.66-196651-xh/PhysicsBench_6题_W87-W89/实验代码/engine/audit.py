from settings import EFFORT, check_cmd
import json,os,glob,csv,hashlib,datetime,collections,re,sys
from pathlib import Path

from quota import master
root=Path.home()/'.codex/sessions'
def digest(s):return hashlib.sha256(s.encode()).hexdigest()
def read(p):return [json.loads(l) for l in p.open() if l.endswith('\n')]
def logfile(tid):return next(root.glob('*/*/*/rollout-*'+tid+'.jsonl'))
ids={master:'主控'};records=[]; audits={}
for file in sorted(Path('jobs').glob('*/job.json')):
 j=file.parent.name;m=json.loads(file.read_text());cmd=m['cmd']
 check_cmd(cmd)
 ev=read(file.parent/'events.jsonl')
 if 'end' not in m: continue
 if not ev or ev[0]['type']!='thread.started':print('no thread',j);continue
 tid=ev[0]['thread_id'];assert tid not in ids;ids[tid]=j
 rr=read(logfile(tid));s=rr[0]['payload'];ctx=[x['payload'] for x in rr if x['type']=='turn_context'];c=ctx[0]
 pp=c['permission_profile'];wp=pp['file_system']['entries'];cwd=cmd[-2]
 ri=[x['payload'] for x in rr if x['type']=='response_item']
 initial=[z for z in ri if z.get('role') in ('developer','user')];user=[z['content'][0]['text'] for z in initial if z['role']=='user']
 raw=json.dumps(initial,ensure_ascii=False);calls=[z for z in ri if z['type'].endswith('_call')]
 ret=[z for z in ri if z['type'].endswith('_call_output')]
 outs='\n'.join(str(x.get('output')) for x in ret);tools=[x.get('name') for x in calls]
 fns=[x.get('input',x.get('arguments','')) for x in calls]
 bad=r'codex_delegation|MEMORY_SUMMARY|Thu Bench|PhysicsBench|pb\.Hy0jNOQU|'+master
 other=set(re.findall(r'/private/tmp/tmp[\w-]{8}',raw+outs+str(fns)))-{cwd}
 expected=Path('inbox/Source') if j.startswith('Source') else (Path(j[-1])/'public' if j.startswith('Solve') else Path('inbox')/j)
 exp={str(q.relative_to(expected)):hashlib.sha256(q.read_bytes()).hexdigest() for q in expected.rglob('*') if q.is_file()}
 checks=dict(input_package=m['initial']==exp, root=s['source']=='exec' and s.get('thread_source')=='user' and s['cwd']==cwd,
 task=len(ctx)==1 and 2<=len(user)<=3 and user[0].startswith('<environment_context>') and user[1]==cmd[-1] and (len(user)==2 or (re.sub(r'<current_date>[^<]+','',user[2])==re.sub(r'<current_date>[^<]+','',re.sub(r'  <(cwd|shell)>[^<>]*</\1>\n','',user[0])))),
 model=c['model']==cmd[cmd.index('--model')+1] and c['effort']==cmd[cmd.index('--effort')+1]==EFFORT,
 fs=pp['network']=='restricted' and pp['file_system']['type']=='restricted' and [x['path'].get('path') for x in wp if x['access']=='write']==[cwd] and all(x['path'].get('path','').startswith(('/tmp/runtime/','/opt/envs/','/opt/homebrew',cwd)) or x['path'].get('value',{}).get('kind')=='minimal' for x in wp),
 context=not re.search(bad,raw+outs),tools=all(x.get('name') in {'exec','wait','apply_patch','view_image'} or (
       x.get('name')=='sleep' and x.get('namespace')=='clock' and x.get('status')=='completed'
       and set(json.loads(x['arguments']))=={'duration_ms'} and isinstance(json.loads(x['arguments'])['duration_ms'],int)
       and any(y.get('call_id')==x.get('call_id') and re.fullmatch(r'Wall time: [0-9.]+ seconds\s+Sleep completed\.',y.get('output','').strip()) for y in ret)) for x in calls), complete=m.get('rc')==0)
 if j.startswith(('Solve','Blind','Rate','Problem2')):
  checks['private']=not re.search(r'1109\.3404|1901\.02770|1710\.03284|1707\.01923|1606\.00525|2508\.04954|1112\.5002|1103\.5691|1905\.08582|1411\.1664|1110\.6641|1802\.02115|2404\.02099|2110\.06860|2502\.02509|2609\.04814|2003\.03809|2608\.08480|2612\.05902|2101\.11240|2109\.15305|2108\.13724|0003158v2|2612\.37210|(?<![0-9])9908165(?![0-9])|1407\.3285|1605\.08678|2210\.09980|2604\.21594|2201\.00085|2610\.16673|1405\.4502|2503\.10531|1911\.08972|1208\.4789|2107\.14504|2605\.00981|2610\.11377|2501\.11640|2609\.24349|gpt-6-(astra|luna|sol)|gpt-6\.3-astra|Source1|Source2|before-source',raw+outs+str(fns),re.I)
 cmds=[e['item'] for e in ev if e.get('item',{}).get('type')=='command_execution' and e['type']=='item.completed']
 a=dict(failed=sum(v.get('exit_code')!=0 for v in cmds),denied=sum('denied by sandbox' in v['aggregated_output'] for v in cmds),executed=[v['command'] for v in cmds],thread=tid,model=c['model'],effort=c['effort'],seconds=round(m.get('end',m['start'])-m['start'],2),checks=checks,other_temp=sorted(other),profile=pp,users=user,inputs_sha256=digest(raw),initial_summary=[(x['role'],len(str(x)),digest(str(x))) for x in initial],calls=tools,commands=fns,returns_sha256=digest(outs),warnings=[str(x)[:240] for x in ev if x['type']=='error'])
 audits[j]=a;print(j,len(tools),[k for k,v in checks.items() if not v],list(other)[:2])
Path('audit.json').write_text(json.dumps(audits,ensure_ascii=False,indent=1))
