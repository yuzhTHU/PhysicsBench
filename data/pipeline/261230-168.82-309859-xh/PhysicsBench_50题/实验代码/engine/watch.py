from pathlib import Path
import time,json
from quota import latest,here
get=lambda p:json.loads(p.read_text())
fs=sorted([w for w in here.glob('W*') if w.is_dir() and w.name[1:].isdigit()],key=lambda w:int(w.name[1:]))
i=sum((w/'decision.json').exists() for w in fs);w=fs[-1]
epoch=here/'records/expand.json'
live=[];errors=[];done=0
for f in sorted(w.glob('jobs/*/job.json')):
 d=get(f)
 if 'rc' not in d:live.append(f.parent.name+'@'+str(round(time.time()-d['start'])))
 elif d['rc']:errors.append(f.parent.name)
 else:done+=1
print(time.strftime('%H:%M'),int(latest()[1]),'%',i*2,'done',w.name,done,' '.join(live),errors,'50@'+str(get(epoch)['start_round']) if epoch.exists() else 'pilot')
if i:print(get(fs[i-1]/'decision.json')['scores'],get(fs[i-1]/'decision.json')['edi'])
