"""Separate intake, one fresh isolated second reader per submission, dry run by default."""
import argparse,datetime,json,os,re,shutil,subprocess,sys
from pathlib import Path
from settings import EFFORT
import run
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'review'))
import flow
from physics import sha,get,put
def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')

def lock(path, obj):
    if path.exists():
        if get(path)!=obj:raise ValueError(f'changed artifact: {path}')
    else:put(path,obj)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('item',help='W81/A')
    parser.add_argument('--execute',action='store_true')
    args=parser.parse_args()
    if not __debug__ or not re.fullmatch('W[0-9]+/[AB]',args.item):parser.error('expected Wnn/A or Wnn/B')
    p=ROOT/args.item
    w,t=p.parent,p.name
    original=get(p/'results.json')
    if original!=get(p/'first.json') or original!=flow.assess(p,None,None,'explore'):
        raise ValueError('exploration grade changed')
    if 'second' in original['codes'] or original['skipped'] or (w/'incidents.json').exists():
        raise ValueError('Anomaly or existing second review. Do not automatically admit.')
    if get(w/'decision.json')['hash'][t]!=sha(p/'results.json'):
        raise ValueError('original result does not match the locked record')
    mapping=get(p/'anon.json')
    second={k:v for k,v in mapping.items() if v['g']==2}
    dest=ROOT/'正式入库'/f'{w.name}-{t}'; wave=dest/w.name
    print('独立补评',args.item, EFFORT, len(second),'份。目标目录',dest)
    if not args.execute:return
    if not get(ROOT/'records/protocol.json').get('end_utc'):raise ValueError('Exploration must be closed first')
    import quota
    master=os.environ['CODEX_THREAD_ID']
    if master==get(ROOT/'records/protocol.json')['master']:raise ValueError('Use a fresh controller')
    for d in [dest/'records',wave/'jobs',wave/'inbox',wave/t]:d.mkdir(parents=True,exist_ok=True)
    # A separate copy of the session auditor and accountant confines all charges to intake.
    if not (dest/'engine').exists():shutil.copytree(ROOT/'engine',dest/'engine')
    if run.hashes(ROOT/'engine')!=run.hashes(dest/'engine'):raise ValueError('engine mismatch')
    quota.here=dest
    quota.master=master
    protocol=dest/'records/protocol.json'
    if not protocol.exists():
        put(protocol,dict(master=master,reset=quota.latest()[2],start_utc=utc(),effort=EFFORT,item=args.item,mode='intake'))
    if get(protocol)['master']!=master or get(protocol).get('end_utc'):raise ValueError('already closed or other controller')
    lock(wave/t/'anon.json',second)
    prompt=(p/'frozen/rater.txt').read_text()
    specs=[]
    for key in sorted(second):
        d=wave/'inbox'/key
        if not d.exists():shutil.copytree(w/'inbox'/key,d)
        if any(f.is_symlink() for f in d.rglob('*')) or run.hashes(d)!=run.hashes(w/'inbox'/key):
            raise ValueError('blind package mismatch')
        specs.append((key,d,prompt,'gpt-6.3-astra',EFFORT))
    run.base=wave
    run.batch(specs)
    subprocess.run([sys.executable,'-B','../engine/audit.py'],cwd=wave,check=True)
    before={m['thread'] for m in get(w/'audit.json').values()}
    now=get(wave/'audit.json')
    if set(now)!=set(second) or any(v['thread'] in before for v in now.values()):raise ValueError('session collision')
    other=[None]*4
    for k,v in second.items():
        if get(wave/'jobs'/k/'job.json')['cmd'][-1]!=prompt:raise ValueError('prompt mismatch')
        other[v['m']]=flow.marks(wave/t,k)
    codes=dict(first=original['codes']['first'],second=other)
    result=flow.fit([codes])[0]
    if result['init']!=original['first']:raise ValueError('first assessment drift')
    lock(dest/'入库评分.json',dict(source=sha(p/'results.json'),codes=codes,first=result['init'],final=result['final']))
    tmp=protocol.with_suffix('.new')
    tmp.write_text(json.dumps(dict(**get(protocol),end_utc=utc()),indent=2))
    tmp.replace(protocol)
    subprocess.run([sys.executable,'-B','engine/account.py'],cwd=dest,check=True)
    print(result['final'])
if __name__=='__main__':main()
