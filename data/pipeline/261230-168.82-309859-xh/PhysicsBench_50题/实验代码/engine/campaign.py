"""Continue in pairs. No retry of any submitted item. Quota guard spans the original weekly window."""
import os,sys,json,time,subprocess,statistics
from pathlib import Path
import quota
root=Path(__file__).resolve().parents[1]
def get(p):return json.loads(p.read_text())
def put(p,x):
 with p.open('x') as f:json.dump(x,f,indent=1,ensure_ascii=False)
def log(msg):
 print(time.strftime('%F %T'),msg,flush=True)
def main():
 while True:
  history=sorted(root.glob('W*/decision.json'),key=lambda f:int(f.parent.name[1:]))
  rows=[get(f) for f in history]
  idx=len(rows)+49
  assert all(f.parent.name=='W'+str(j+49) for j,f in enumerate(history))
  trial=root/'records/expand.json'
  if not trial.exists() and rows:
   pair=rows[-1]
   # A minimum qualifying pair with substantive submissions starts a disjoint 50-item sample.
   if pair['clear'] and pair['mean'] is not None and pair['mean']>=168 and pair['above']:
    put(trial,dict(start_round=idx,at=time.time(),basis=idx-1,edi=pair['edi'],target=50))
  size=(idx-get(trial)['start_round'])*2 if trial.exists() else 0
  if size==50:
   log('50-item sample complete');break
  assert 0<=size<50 and not (root/'records/weekly-stop.json').exists()
  usage=quota.check('before-W'+str(idx));w=root/('W'+str(idx))
  for d in ('jobs','inbox'):(w/d).mkdir(exist_ok=True,parents=True)
  meta=w/'round.json'
  if not meta.exists():put(meta,{'start':time.time(),'batch':'扩测' if trial.exists() else '校准','week':usage,'previous':idx-1})
  log((w.name,get(meta)['batch'],usage,'completed',len(rows)*2,'of50',size))
  with (w/'wave.log').open('a') as out:
   rc=subprocess.call([sys.executable,'-B','../engine/wave.py'],cwd=w,stdout=out,stderr=subprocess.STDOUT)
  if rc:
   log(('halt',w.name,rc));sys.exit(rc)
  assert (w/'decision.json').exists()
  log(get(w/'decision.json')['edi'])
  quota.check(w.name+'_complete')
  if (root/'engine/report.py').exists():
   with (root/'records/report.log').open('a') as f:
    subprocess.run([sys.executable,'-B','engine/report.py'],cwd=root,stdout=f,stderr=subprocess.STDOUT,check=True)
if __name__=='__main__':main()
