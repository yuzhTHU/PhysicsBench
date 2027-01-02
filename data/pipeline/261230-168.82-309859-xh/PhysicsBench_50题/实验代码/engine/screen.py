"""Pre-dispatch diagnostics. Uses W15 code, never touches an answer, rubric or marks."""
from pathlib import Path
import re,sys,json,time,hashlib
from difficulty_screen import code,strict_bound,limits
def screen(w,t,who,save=True):
 cap=strict_bound()
 raw=w/'jobs'/who/'output/result.md'
 s=raw.read_text().replace('*','').replace('`','')
 scenarios=['GGMF','GMHF','GMFF','GGMH']
 result={}
 for k in t:
  m=re.findall(r'(?m)^\s*(?:题号\s*)?'+k+r'[ \t:：|]+G\s*[=＝]\s*([012]{10})[ ,；，|\t]+M\s*[=＝]\s*([012]{10})[ ,；，|\t]+H\s*[=＝]\s*([012]{10})',s)
  assert len(m)==1,(k,who,m)
  codes=dict(zip('GMHF',list(m[0])+['2'*10]))
  points={name:code(v) for name,v in codes.items()}
  a={}
  for spec in scenarios:
   values=[points[q] for q in spec]
   total,gap,single,joint=limits(values,cap)
   a[spec]=dict(total=float(total),gap=float(gap),single=single,joint=joint)
  result[k]=dict(codes=codes,points={z:float(p) for z,p in points.items()},scenarios=a)
  if save:print(w.name,who,k,*points.values(),*[v['total'] for v in a.values()])
 evidence=dict(who=who,sha256=hashlib.sha256(raw.read_bytes()).hexdigest(),cap=float(cap),result=result)
 file=w/('screen-'+who+'.json')
 if not file.exists() and save:file.write_text(json.dumps(dict(at=time.time(),**evidence),ensure_ascii=False,indent=1))
 stored=json.loads(file.read_text());at=stored.pop('at')
 assert stored==evidence
 assert at>=json.loads((raw.parent.parent/'job.json').read_text())['end']
 next_step='Answer1' if who.startswith('Problem2') else 'Problem1'
 after=w/'jobs'/next_step/'job.json'
 if after.exists():assert at<=json.loads(after.read_text())['start']
 return result
if __name__=='__main__':
 for who in sys.argv[2:]:screen(Path.cwd(),sys.argv[1],who)
