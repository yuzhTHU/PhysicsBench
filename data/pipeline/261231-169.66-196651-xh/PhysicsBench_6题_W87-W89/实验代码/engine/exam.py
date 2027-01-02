from settings import EFFORT
from incident import accepted
from run import *
import run
root=run.base=Path.cwd()
t=sys.argv[2]
base=root/t
import secrets,random,re
def one(q):return q.read_text().strip()
def load(p):return json.loads(Path(p).read_text())
def store(p,v):
 with open(p,'x') as f:json.dump(v,f,ensure_ascii=False,indent=2)
models=['gpt-6-luna','gpt-6-sol','gpt-6-astra','gpt-6.3-astra']
def freeze():
 for f in ['exam.txt','question.txt','rule.md','rubric.md','reference.md','solver.txt','rater.txt','single.txt','grading.js']:
  assert (base/'frozen'/f).is_file()
 assert (base/'public/question.txt').read_bytes()==(root/'inbox/Answer'/('Q'+t+'.txt')).read_bytes()
 if (root/'inbox/Problem2'/(t+'.txt')).read_bytes()!=(base/'public/question.txt').read_bytes():
  assert (root/'revision.diff').is_file()
 store(base/'frozen.json',dict(at=time.time(),files=hashes(base/'frozen'),public=hashes(base/'public')))
def runex():
 assert not any((root/'jobs').glob('Solve?'+t))
 assert set(hashes(base/'public'))=={'question.txt','exam.txt'}
 assert not list((root/'jobs').glob('Solve?'+t))
 assert hashes(base/'frozen')==load(base/'frozen.json')['files']
 assert hashes(base/'public')==load(base/'frozen.json')['public']
 batch([('Solve'+str(i)+t,base/'public',(base/'frozen/solver.txt').read_text(),m,EFFORT) for i,m in enumerate(models)])
def rate():
 assert hashes(base/'frozen')==load(base/'frozen.json')['files']
 assert all(accepted(root,j,a) for j,a in load(root/'audit.json').items() if j.startswith('Solve') and j.endswith(t))
 assert len([j for j in load(root/'audit.json') if j.startswith('Solve') and j.endswith(t)])==4
 specs=[];mapping={}
 for g in [1,2]:
  order=list(range(4));random.SystemRandom().shuffle(order)
  for i,m in enumerate(order):
   k='Rate'+str(g)+'_'+str(i)+t;a='V'+secrets.token_hex(4)
   mapping[k]=dict(blind=a,m=m,g=g)
   folder=root/'inbox'/k;folder.mkdir()
   out=root/'jobs'/('Solve'+str(m)+t)/'output'
   (folder/a).mkdir()
   for p in out.rglob('*'):
    if p.is_file() and p!=out/'answer.txt' and '__pycache__' not in p.parts:
     d=folder/a/p.relative_to(out);d.parent.mkdir(parents=True,exist_ok=True);cwd=load(out.parent/'job.json')['cmd'][-2].encode(); d.write_bytes(p.read_bytes().replace(cwd,b'.'))
   paper=(out/'answer.txt').read_text() if (out/'answer.txt').exists() else ''
   assert paper.strip() or (base/'no_submission'/str(m)).exists()
   parts=['# 匿名号 '+a]
   for heading,name in [('公开题面','question.txt'),('考试说明','exam.txt'),('科学参考','reference.md'),('评分证据','rubric.md')]:
    parts+=['## '+heading,one(base/'frozen'/name)]
   parts+=['## 匿名答卷',paper]
   (folder/'pack1.md').write_text('\n\n'.join(parts))
   shutil.copyfile(base/'frozen/rule.md',folder/'rule.md')
   shutil.copytree(base/'frozen/details',folder/'details')
   for p in folder.rglob('*'):
    if p.is_file():
     assert not re.search(r'(?i)gpt-6|PhysicsBench|Thu Bench|01a2b7|/private/tmp/|Source[12]|Solve[0-3]|1710\.03284|1707\.01923|1606\.00525|2508\.04954|1112\.5002|1103\.5691|1905\.08582|1411\.1664|1110\.6641|1802\.02115|2404\.02099|2110\.06860|2502\.02509|2609\.04814|2003\.03809|2608\.08480|2612\.05902|2101\.11240|2109\.15305|2108\.13724|0003158v2|2612\.37210|(?<![0-9])9908165(?![0-9])|1407\.3285|1605\.08678|2210\.09980|2604\.21594|2201\.00085|2610\.16673|1405\.4502|2503\.10531|1911\.08972|1208\.4789|2107\.14504|2605\.00981|2610\.11377|2501\.11640|2609\.24349|原始模型编号',p.read_bytes().decode('utf8','ignore')),k
   specs.append((k,folder,(base/'frozen/rater.txt').read_text(),'gpt-6.3-astra',EFFORT))
 store(base/'anon.json',mapping);batch(specs)
def collect():
 l=[dict(m=i,model=m) for i,m in enumerate(models)]
 for k,d in load(base/'anon.json').items():
  a,c,x=one(Path('jobs')/k/'output/marks.tsv').split('\t')
  assert d['blind']==a and re.fullmatch('[012]{10}',c) and x
  l[d['m']]['r'+str(d['g'])]=c;l[d['m']]['note'+str(d['g'])]=x
 store(base/'scores.json',l)
if __name__=='__main__':dict(freeze=freeze,solve=runex,rate=rate,collect=collect)[sys.argv[1]]()
