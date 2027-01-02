"""Project-specific local Codex seat. No external providers, isolated working directory."""
from pathlib import Path
import threading,datetime,json,os,tempfile,shutil,subprocess,sys,time,hashlib
BASE=None
LIMIT=threading.BoundedSemaphore(8)
reserve_lock=threading.Lock()
PYHOME=Path(sys.prefix).resolve()
def weekly():
    start=os.environ.get('CODEX_THREAD_ID','')
    logs=Path.home()/'.codex'/'sessions'
    tids=[start] if start else []
    for p in sorted(BASE.glob('**/events.jsonl'),key=lambda p:p.stat().st_mtime,reverse=True)[:10]:
        try:
            with p.open() as f:tids.append(json.loads(f.readline())['thread_id'])
        except (OSError,KeyError,ValueError):continue
    values=[]
    for tid in set(tids):
        for i in range(3):
            sub=logs/(datetime.datetime.now()-datetime.timedelta(days=i)).strftime('%Y/%m/%d')
            p=next(sub.glob('rollout-*'+tid+'.jsonl'),None)
            if not p:continue
            with p.open('rb') as f:
                f.seek(max(p.stat().st_size-3000000,0))
                for line in reversed(f.read().splitlines()):
                    if b'"rate_limits":{' not in line:continue
                    try:
                        event=json.loads(line)
                        r=event['payload']['rate_limits']
                        if r['limit_id']!='codex':continue
                        d=next(d for d in (r.get('primary'),r.get('secondary')) if d and d.get('window_minutes')==10080)
                        values.append((event['timestamp'],float(d['used_percent']),int(d['resets_at'])))
                        break
                    except (StopIteration,KeyError,TypeError,ValueError):continue
            break
    if not values:
        for date in [datetime.datetime.now()-datetime.timedelta(days=i) for i in (0,1)]:
            folder=logs/date.strftime('%Y/%m/%d')
            if not folder.exists():continue
            for file in sorted(folder.glob('rollout-*.jsonl'),key=lambda f:f.stat().st_mtime,reverse=True)[:8]:
                with file.open('rb') as fp:
                    fp.seek(max(0,file.stat().st_size-1500000))
                    for line in reversed(fp.read().splitlines()):
                        if b'"rate_limits":{' not in line:continue
                        try:
                            ev=json.loads(line)
                            r=ev['payload']['rate_limits']
                            if r.get('limit_id')!='codex':continue
                            d=next(z for z in [r.get('primary'),r.get('secondary')] if z and z.get('window_minutes')==10080)
                            values.append((ev['timestamp'],float(d['used_percent']),int(d['resets_at'])))
                            break
                        except (ValueError,KeyError,StopIteration,TypeError):continue
            if values:break
    if not values:raise RuntimeError('No weekly telemetry')
    latest=max(values)
    return latest[0],max(v[1] for v in values if abs(v[2]-latest[2])<=3600),latest[2]
def check(context):
    stamp,usage,deadline=weekly()
    with (BASE/'quota.tsv').open('a') as f:print(stamp,usage,deadline,context,file=f,sep='\t')
    with mutex:return gate(usage,deadline)
mutex=threading.Lock()
def gate(usage,deadline):
    window=BASE/'窗口'
    try:
        with window.open('x') as f:f.write(str(deadline))
    except FileExistsError:pass
    if (BASE/'STOP').exists() or usage>=70 or time.time()>=deadline or abs(int(window.read_text())-deadline)>3600:
        raise RuntimeError('weekly limit, window change, or manual stop')
    return usage
def command(work,model):
    cmd=['codex','exec','--skip-git-repo-check','--no-read-memories','--no-subagents','--web-search','disabled','--color','never','--json','--model',model,'--effort','medium']
    for a in ('apps','plugins','memories','shell_snapshot'):cmd+=['--disable',a]
    folders={':minimal':'read',':workspace_roots':{'.':'write'},str(PYHOME):'read',str(PYHOME.parent/'.runtime'):'read','/opt/homebrew':'read'}
    fs='{'+','.join(json.dumps(k)+'='+('{"."="write"}' if isinstance(v,dict) else json.dumps(v)) for k,v in folders.items())+'}'
    for a in ('default_permissions="isobox"','permissions.isobox.filesystem='+fs,'permissions.isobox.network.enabled=false','shell_environment_policy.inherit="core"','shell_environment_policy.set.PATH="'+str(PYHOME/'bin')+':/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"','allow_login_shell=false','approval_policy="never"'):
        cmd+=['-c',a]
    return cmd+['-C',str(work),'-']
def sha(b):return hashlib.sha256(b).hexdigest()
def save(path,data):
    t=path.with_suffix('.part')
    t.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    t.replace(path)
def run(job,model,prompt,files):
    req={'model':model,'effort':'medium','prompt':prompt,'files':{k:sha(v) for k,v in files.items()}}
    if (job/'receipt.json').exists():
        meta=json.loads((job/'receipt.json').read_text())
        if req!=meta['request'] or sha((job/'reply.md').read_bytes())!=meta['reply'] or sha((job/'events.jsonl').read_bytes())!=meta['events']:raise RuntimeError(f'input or output drift {job}')
        return (job/'reply.md').read_text()
    with LIMIT:
        if weekly()[1]>=69:
            # 接近周额度阈值时，每个请求等上一张回执返回后再检查用量。
            with reserve_lock:return execute(job,model,prompt,files,req)
        return execute(job,model,prompt,files,req)
def execute(job,model,prompt,files,req):
    used=check(job.relative_to(BASE))
    job.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir='/private/tmp' if sys.platform=='darwin' else None) as tmp:
        work=Path(tmp)
        for k,b in files.items():
            p=work/k
            if not p.resolve().is_relative_to(work):raise ValueError(k)
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(b)
        start=time.time()
        cmd=command(work,model)
        save(job/'request.json',dict(request=req,start=start,cmd=cmd))
        print('START',job.relative_to(BASE),used,flush=True)
        with (job/'events.jsonl').open('wb') as out,(job/'err').open('wb') as err:
            rc=subprocess.run(cmd,cwd=work,stdout=out,stderr=err,input=prompt.encode()).returncode
        events=(job/'events.jsonl').read_bytes()
        replies=[];tid=None;e={}
        for line in events.splitlines():
            e=json.loads(line)
            if e['type']=='thread.started':tid=e['thread_id']
            if e['type']=='item.completed' and e.get('item',{}).get('phase')=='final_answer':replies.append(e['item']['text'])
        if rc or len(replies)!=1 or not replies[0].strip() or e.get('type')!='turn.completed' or not tid:
            tail=(events[-2000:]+(job/'err').read_bytes()[-500:]).decode(errors='ignore').lower()
            if any(s in tail for s in ('usage limit','quota exceeded','insufficient_quota','weekly limit')):(BASE/'STOP').write_text('usage limit '+str(job))
            raise RuntimeError(f'No valid receipt {job}, rc={rc}')
        answer=replies[0]
        (job/'reply.md').write_text(answer)
        for p in work.rglob('*'):
            if p.is_symlink() or not p.is_file() or p.stat().st_nlink!=1:continue
            rel=str(p.relative_to(work))
            if rel in files:
                if sha(p.read_bytes())!=req['files'][rel]:raise RuntimeError('input changed '+rel)
            elif p.stat().st_size<=8*1024**2 and '__pycache__' not in rel:
                dst=job/'attachments'/rel;dst.parent.mkdir(exist_ok=True,parents=True)
                shutil.copyfile(p,dst)
        save(job/'receipt.json',dict(request=req,start=start,end=time.time(),thread=tid,rc=rc,usage=e.get('usage'),events=sha(events),reply=sha(answer.encode())))
        print('DONE',job.relative_to(BASE),int(time.time()-start),flush=True)
        return answer
