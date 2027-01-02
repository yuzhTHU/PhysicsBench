"""Read a round locally without emitting questions, answers, prompts or full logs."""
from pathlib import Path
import json,sys,collections
base=Path(__file__).resolve().parents[1]
def read(p):return json.loads(p.read_text())
def show(w):
 q=collections.Counter();pending=[];bad=[];blanks=[];incomplete=[];tokens=0;parts=0
 for path in sorted((w/'jobs').glob('*/job.json')):
  p=path.parent;j=p.name;spec=read(path)
  if 'end' not in spec:pending.append(j);continue
  if spec.get('rc')!=0:bad.append(j)
  key=''.join(c for c in j if c.isalpha()).removesuffix(j[-1] if j.startswith(('Solve','Rate')) else '')
  q[key]+=1
  if key=='Solve':
   paper=p/'output/answer.txt'
   if not paper.exists() or not paper.read_text().strip():blanks.append(j)
  if key in ('Solve','Rate'):continue
  ev=p/'events.jsonl'
  if not ev.exists() or not ev.stat().st_size:incomplete.append(j);continue
  usage=json.loads(ev.read_text().splitlines()[-1]).get('usage')
  if not usage:incomplete.append(j);continue
  parts+=1
  tokens+=usage['input_tokens']-usage['cached_input_tokens']+usage['output_tokens']
 gates='/'.join(k for k in ('选文','改题后') if (w/f'删项记录-{k}.json').exists())
 state=read(w/'decision.json')['decision'] if (w/'decision.json').exists() else '尚无结论'
 fmt=lambda x:','.join(x) or '无'
 print(w.name,'构造',str(parts)+'/8',tokens/2,'删项',gates or '未做','作答',q['Solve'],'评阅',q['Rate'],'运行中',fmt(pending),'异常',fmt(bad),'未实答',fmt(blanks),'用量缺失',fmt(incomplete),state)
for w in sorted(base.glob('W[0-9][0-9]')):
 if len(sys.argv)==1 or w.name in sys.argv[1:]:show(w)
