"""Local replay of the W50-W74 pilot. No Codex, no credentials, no solver attachment execution."""
from pathlib import Path
import argparse, contextlib, csv, hashlib, io, json, math, os, shutil, subprocess, sys, tempfile, zipfile
if not __debug__:raise RuntimeError('复核需要启用断言，请去掉 -O')
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
DATA=ROOT/'实验记录'
ENGINE=HERE/'engine'
sys.path.insert(0,str(ENGINE))
import verify_packs
verify_packs.root=DATA
WAVES=[f'W{i}' for i in range(50,75)]
IDS=[f'{w}/{t}' for w in WAVES for t in 'AB']
def get(p):return json.loads(p.read_text(encoding='utf8'))
def table(p):
 with p.open(encoding='utf-8-sig',newline='') as fp:return list(csv.DictReader(fp))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def archive():
 with zipfile.ZipFile(ROOT/'统计与复核/实验流程源码.zip') as z:
  assert len(z.namelist())==37
  for n in z.namelist():assert (HERE/n).read_bytes()==z.read(n),n
 with zipfile.ZipFile(ROOT/'50题题面.zip') as z:
  assert len(z.namelist())==100
  for k in IDS:
   for name in ('exam.txt','question.txt'):assert z.read(k+'/'+name)==(DATA/k/'public'/name).read_bytes()
 assert sorted(x.name for x in DATA.glob('W*') if x.is_dir())==WAVES
 sessions=set()
 for wn in WAVES:
  w=DATA/wn
  audit=get(w/'audit.json')
  assert len(audit)==33
  for j,a in audit.items():
   assert a['thread'] not in sessions
   sessions.add(a['thread'])
   with (w/'jobs'/j/'events.jsonl').open() as h:assert json.loads(h.readline())['thread_id']==a['thread']
  for tag in ['Source1','Source2','Problem2']:
   assert get(w/f'partial-{tag}.json')['sha']==digest(w/'jobs'/tag/'reply.md')
  ab=[get(w/('删项'+x+'.json')) for x in ['选文','改后']]
  assert ab[0]['result']==ab[1]['result']
  for obj in ab:
   for name,h in obj['hash'].items():assert digest(DATA/name)==h,name
  for t in 'AB':
   with contextlib.redirect_stdout(io.StringIO()):verify_packs.check(w/t)
   seal=get(w/t/'frozen.json')
   for sub,key in [('frozen','files'),('public','public')]:
    for n,h in seal[key].items():assert digest(w/t/sub/n)==h,(wn,t,n)
   assert digest(w/t/'results.json')==get(w/'decision.json')['hash'][t]
 print('源码 37 个文件与原包一致，50 份题面、825 个正式会话、400 份匿名评卷包通过核对。',flush=True)
def score(tmp):
 # Give the archived Node programs a disposable copy of only their required inputs.
 (tmp/'records').mkdir()
 for n in ['rescore.js','group.js','base/frozen/grading.js']:
  dst=tmp/'engine'/n;dst.parent.mkdir(exist_ok=True,parents=True)
  shutil.copyfile(ENGINE/n,dst)
 for wn in WAVES:
  src=DATA/wn
  for mask in ('config.json','decision.json','?/anon.json','?/results.json','jobs/Rate*/output/marks.tsv','jobs/Solve*/job.json','jobs/Solve*/output/answer.txt'):
   for f in src.glob(mask):
    dst=tmp/f.relative_to(DATA);dst.parent.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(f,dst)
 subprocess.run(['node','engine/rescore.js'],cwd=tmp,check=True)
 res=get(tmp/'records/replay.json')
 assert [r['q'] for r in res]==IDS
 assert res==get(DATA/'records/replay.json')
 assert res[:44]==get(HERE/'运行依据/前44题复核.json')
 csvrows=table(ROOT/'50题成绩.csv')
 assert [r['题号'] for r in csvrows]==IDS
 for r,row in zip(res,csvrows):
  assert [float(row[x]) for x in ('Luna','Sol','6Astra','6.3Astra')]==r['y']
  assert abs(float(row['EDI'])-r['d'])<1e-9
  assert (row['原联合达标']=='True')==r['joint']
 groups=json.loads(subprocess.check_output(['node','engine/group.js'],cwd=tmp))
 gs=table(ROOT/'统计与复核/题组拟合.csv')
 assert len(gs)==len(groups)==5
 for x,y in zip(groups,gs):
  for name,col in [('meanEDI','逐题平均EDI'),('d','题组EDI'),('a','Slope'),('info','平均信息量'),('n','题数'),('high','难度170至175'),('joint','原联合达标')]:
   assert abs(float(y[col])-x[name])<1e-9,(col,y,x)
 g=groups[3]
 print(f"200 个卷分与 50 个 EDI 复算一致，前 44 题未变。题组 EDI {g['d']:.2f}，逐题平均 {g['meanEDI']:.2f}。",flush=True)
def numerical(tmp):
 import numpy as np
 import physics
 tmp=tmp/'physics';tmp.mkdir()
 prev=tmp/'W49';prev.mkdir()
 shutil.copyfile(HERE/'运行依据/初始去重.json',prev/'config.json')
 for wn in WAVES:
  w=tmp/wn;w.mkdir();stored=DATA/wn
  choices=physics.options(w)
  selected=get(stored/'config.json')
  menu=get(stored/'options.json')
  assert len(menu)==3
  for index,cfg,_ in menu:assert choices[index]==cfg,(wn,index)
  assert selected in choices
  shutil.copyfile(stored/'config.json',w/'config.json')
  got=physics.evaluate(selected,full=True,dual=True)
  expected=get(stored/'删项改后.json')['result']
  for t in 'AB':
   a,b=got[t],expected[t]
   np.testing.assert_allclose(a['table'],b['table'],rtol=2e-6,atol=4e-11)
   assert a['tests'].keys()==b['tests'].keys()
   for k,v in a['tests'].items():
    np.testing.assert_allclose(v['value'],b['tests'][k]['value'],rtol=2e-6,atol=4e-11)
    assert v['count']==b['tests'][k]['count'],(wn,t,k)
 print('25 轮候选配置、50 题两套参考算法和每题 8 组对照数值复算通过。',flush=True)
if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--physics',action='store_true',help='另行复算两套物理参考与删项实验')
 args=parser.parse_args()
 archive()
 with tempfile.TemporaryDirectory() as d:
  score(Path(d))
  if args.physics:numerical(Path(d))
 subprocess.run([sys.executable,'-B',str(HERE/'token统计.py'),'--check'],check=True)
