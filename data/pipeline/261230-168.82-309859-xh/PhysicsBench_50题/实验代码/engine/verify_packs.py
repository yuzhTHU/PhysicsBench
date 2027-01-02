"""Independent offline check of the two anonymous copies of every submission.
Do not execute attachments. Normalization is confined to replacing the solver working path.
"""
from pathlib import Path
import json,hashlib,os
root=Path(__file__).resolve().parent.parent
def read(p):return json.loads(p.read_text())
def job(w,j):return read(w/'jobs'/j/'job.json')
def digest(x):return hashlib.sha256(x).hexdigest()
def files(folder,omit=()):
 return {str(f.relative_to(folder)):f for f in folder.rglob('*') if f.is_file() and f.name not in omit and '__pycache__' not in f.parts}
def check(p):
 w=p.parent;t=p.name;f=p/'frozen'
 anon=read(p/'anon.json');snap=read(p/'frozen.json')
 assert snap['at']>=max(job(w,k+z)['end'] for k in ('Source','Problem','Answer','Grading') for z in '12')
 assert set(files(p/'public'))=={'exam.txt','question.txt'}
 for n in ['exam.txt','question.txt']:assert (p/'public'/n).read_bytes()==(f/n).read_bytes()
 details={s:digest(z.read_bytes()) for s,z in files(f/'details').items()}
 groups=set()
 for k,a in anon.items():
  j='Solve'+str(a['m'])+t
  r=job(w,k);m=job(w,j)
  assert r['start']>=m['end'] and m['start']>=snap['at']
  for z,name in [(m,'solver'),(r,'rater')]:
   assert z['cmd'][-1]==(root/'engine/base/frozen'/(name+'.txt')).read_text()
   assert '--no-read-memories' in z['cmd'] and '--no-subagents' in z['cmd'] and 'permissions.isobox.network.enabled=false' in z['cmd']
  out=w/'jobs'/j/'output';folder=w/'inbox'/k
  src=files(out,('answer.txt',));dst=files(folder/a['blind'])
  assert src.keys()==dst.keys(),k
  for s,z in src.items():
   assert digest(z.read_bytes().replace(m['cmd'][-2].encode(),b'.'))==digest(dst[s].read_bytes()),(k,s)
  assert details=={s:digest(z.read_bytes()) for s,z in files(folder/'details').items()}
  assert (folder/'rule.md').read_bytes()==(f/'rule.md').read_bytes()
  assert set(x.name for x in folder.iterdir())=={'rule.md','details',a['blind'],'pack1.md'}
  paper=out/'answer.txt'
  txt=['# 匿名号 '+a['blind']]
  for title,n in [('公开题面','question.txt'),('考试说明','exam.txt'),('科学参考','reference.md'),('评分证据','rubric.md')]:
   txt+=['## '+title,(f/n).read_text().strip()]
  txt+=['## 匿名答卷',paper.read_text() if paper.exists() else '']
  assert (folder/'pack1.md').read_text()=='\n\n'.join(txt)
  for path in [folder/'pack1.md',*(folder/'details').rglob('*'),*files(p/'public').values()]:
   if path.is_file():
    assert not any(i in path.read_bytes() for i in [b'2110.06860',b'1910.10042',b'2612.05902',b'gpt-6-sol',b'gpt-6-astra',b'gpt-6.3-astra']),path
  groups.add((a['m'],a['g']))
 assert len(groups)==len(anon)==8
 print(p.name,len(anon),'packs OK')
if __name__=='__main__':
 for item in sorted(root.glob('W*/[A-Z]/results.json')):check(item.parent)
