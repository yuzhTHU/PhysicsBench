"""Run one fresh, explicitly sized series. No CLI model call without --execute."""
import argparse,datetime,json,os,sys,time,subprocess
from pathlib import Path
from settings import EFFORT,check_cmd
from physics import root,put,get,sha
from quota import latest,check,master,manifest,logfile

def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00","Z")

def main():
    if not __debug__:raise RuntimeError("Assertions required")
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('--pairs',type=int,required=True)
    arg.add_argument('--mode',choices=['explore'],default='explore')
    arg.add_argument('--execute',action='store_true')
    a=arg.parse_args()
    if not 1<=a.pairs<=3:arg.error("The sealed selection covers up to three pairs")
    history=get(root/'records/history.json')
    start=max(int(w[1:]) for w in history)+1
    settings=dict(rounds=list(range(start,start+a.pairs)),items=a.pairs*2,mode=a.mode,
                  effort=EFFORT,construction_pair_limit=100000,prompt_solver=False,prompt_rater=True,delivery="direct-v1",layout="compact",selection="imaginary-five",
                  selection_hash=sha(root/"records/screen.json"),first_review="one-reader-per-item",formal="full")
    print(json.dumps(settings),flush=True)
    if not a.execute:return
    protocol=root/'records/protocol.json'
    if not protocol.exists():
        for attempt in range(7):
            try:
                _,_,reset=latest()
                break
            except (RuntimeError, FileNotFoundError, StopIteration):
                if attempt==6:raise
                time.sleep(5)
        # Attribute the controller from its first instruction for this run, including launch.
        starts=[]
        with logfile(master).open() as file:
            for line in file:
                if not line.endswith('\n') or 'PBI87-RUN' not in line:continue
                event=json.loads(line)
                if event['payload'].get('role')=='user':starts.append(event['timestamp'])
        put(protocol,dict(**settings,master=master,start_utc=starts[-1] if starts else utc(),reset=reset))
    meta=manifest()
    if any(meta.get(k)!=v for k,v in settings.items()):
        raise ValueError("Existing experiment has a different plan. Use a fresh series.")
    if os.environ.get('CODEX_THREAD_ID')!=meta['master']:
        raise ValueError("Run from the original controller session for correct usage attribution")
    for i in meta['rounds']:
        w=root/f'W{i}'
        for f in w.glob('jobs/*/job.json'):check_cmd(get(f)['cmd'])
        if (w/'decision.json').exists():continue
        check(w.name+'_before')
        for sub in ('jobs','inbox'):(w/sub).mkdir(parents=True,exist_ok=True)
        if not (w/'round.json').exists():
            put(w/'round.json',dict(start=time.time(),previous=i-1,effort=EFFORT))
        with (w/'wave.log').open('a') as log:
            subprocess.run([sys.executable,'-B','../engine/wave.py','--test'],
                           cwd=w,stdout=log,stderr=subprocess.STDOUT,check=True)
        print(w.name,get(w/'decision.json')['edi'],flush=True)
        if i==meta['rounds'][-1]:
            tmp=protocol.with_suffix('.new')
            tmp.write_text(json.dumps(dict(**meta,end_utc=utc()),indent=2))
            tmp.replace(protocol)
        subprocess.run([sys.executable,'-B','engine/account.py'],cwd=root,check=True)
    if not manifest().get('end_utc'):
        tmp=protocol.with_suffix('.new')
        tmp.write_text(json.dumps(dict(**meta,end_utc=utc()),indent=2))
        tmp.replace(protocol)
    subprocess.run([sys.executable,'-B','engine/account.py'],cwd=root,check=True)
    subprocess.run([sys.executable,'-B','engine/check_trial.py','--physics'],cwd=root,check=True)
if __name__=='__main__':main()
