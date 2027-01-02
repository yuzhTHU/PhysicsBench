from pathlib import Path
import os,time,json,sys,datetime
here=Path(__file__).resolve().parents[1]
root=Path.home()/'.codex/sessions'
def manifest():
 p=here/'records/protocol.json'
 return json.loads(p.read_text()) if p.exists() else {}
master=manifest().get('master') or os.environ.get('CODEX_THREAD_ID')
if not master:raise RuntimeError('No parent Codex session')

def tail(p,size=1500000):
 with p.open('rb') as f:
  f.seek(max(0,p.stat().st_size-size))
  return f.read().decode('utf8','ignore').splitlines()
def logfile(tid):
 now=datetime.datetime.now()
 for i in range(3):
  dir=root/(now-datetime.timedelta(days=i)).strftime('%Y/%m/%d')
  f=next(dir.glob('rollout-*'+tid+'.jsonl'),None)
  if f:return f
 return next(root.glob('*/*/*/rollout-*'+tid+'.jsonl'),None)
def latest():
 ms=logfile(master)
 pool=[ms] if ms else []
 for f in sorted(here.glob('W*/jobs/*/events.jsonl'),key=lambda p:p.stat().st_mtime,reverse=True)[:7]:
  try:q=logfile(json.loads(f.open().readline())['thread_id'])
  except Exception:continue
  if q:pool.append(q)
 vals=[]
 for p in pool:
  for line in reversed(tail(p)):
   if '"rate_limits":{' not in line:continue
   try:x=json.loads(line);d=x['payload']['rate_limits'];v=d['primary']
   except Exception:continue
   if d['limit_id']=='codex' and v and v.get('window_minutes')==10080:
    vals.append((x['timestamp'],float(v['used_percent']),int(v['resets_at'])));break
 if not vals:raise RuntimeError('No weekly usage telemetry')
 return max(vals)
def check(context):
 reset=manifest()['reset']
 stop=here/'records/weekly-stop.json'
 if stop.exists():raise RuntimeError('weekly limit')
 x=latest()
 with (here/'records/week.csv').open('a') as f:print(*x,context,sep=',',file=f)
 if x[1]>=100 or x[2]<reset-3600 or x[2]>reset+86400 or time.time()>=min(reset,x[2]):
  stop.write_text(json.dumps([*x,context]));raise RuntimeError('weekly limit')
 return x[1]
if __name__=='__main__':print(latest() if len(sys.argv)==1 else check(sys.argv[1]))
