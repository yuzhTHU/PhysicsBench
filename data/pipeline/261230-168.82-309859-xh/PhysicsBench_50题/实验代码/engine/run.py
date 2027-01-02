from pathlib import Path
import tempfile,shutil,json,time,subprocess as sp,sys,hashlib,os,concurrent.futures as cf
base=Path(__file__).resolve().parent
def hashes(p):return {str(q.relative_to(p)):hashlib.sha256(q.read_bytes()).hexdigest() for q in sorted(p.rglob('*')) if q.is_file()}
def run(spec):
 key,src,prompt,model,effort=spec
 from quota import check
 check(base.name+'_'+key)
 if (base/'jobs'/key/'job.json').exists():
  assert json.loads((base/'jobs'/key/'job.json').read_text())['rc']==0
  return
 job=base/'jobs'/key; job.mkdir()
 work=Path(tempfile.mkdtemp(dir='/private/tmp'));shutil.copytree(src,work,dirs_exist_ok=True)
 cmd=['codex','exec','--skip-git-repo-check','--no-read-memories','--no-subagents','--web-search','disabled','--color','never','--json','--model',model,'--effort',effort]
 for a in ['apps','plugins','memories','shell_snapshot']:cmd+=['--disable',a]
 for a in ['default_permissions="isobox"','permissions.isobox.filesystem={":minimal"="read",":workspace_roots"={"."="write"},"/opt/envs/python"="read","/opt/envs/.runtime"="read","/opt/homebrew"="read"}','permissions.isobox.network.enabled=false','shell_environment_policy.inherit="core"','shell_environment_policy.set.PATH="/opt/envs/python/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"']:cmd+=['-c',a]
 cmd+=["-c","allow_login_shell=false"]
 cmd+=['-C',str(work),prompt]
 meta=dict(cmd=cmd,initial=hashes(work),start=time.time())
 def save():(job/'job.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2))
 save()
 with open(job/'events.jsonl','w') as out, open(job/'err','w') as err:
  rc=sp.call(cmd,cwd=work,stdout=out,stderr=err,stdin=sp.DEVNULL)
 if rc and any(v in (job/'events.jsonl').read_text()[-2500:].lower() for v in ('usage limit','quota exceeded','insufficient_quota','weekly limit')):
  (base.parent/'records/weekly-stop.json').write_text(json.dumps(dict(at=time.time(),job=base.name+'/'+key,reason='usage-limit')))
 from direct import capture
 if not rc:capture(key,work,job,meta)
 final=hashes(work);meta.update(end=time.time(),rc=rc,final=final);save()
 for f,h in final.items():
  if meta['initial'].get(f)!=h and not (work/f).is_symlink():
   dst=job/'output'/f;dst.parent.mkdir(exist_ok=True,parents=True);shutil.copyfile(work/f,dst)
 print(key,rc,int(meta['end']-meta['start']),[i for i in final if i not in meta['initial']][:10],flush=True)
def batch(specs):
 with cf.ThreadPoolExecutor(max_workers=int(os.environ.get("PB_WORKERS","4"))-sum("end" not in json.loads(x.read_text()) for x in (base/"jobs").glob("Solve*/job.json"))) as e:list(e.map(run,specs))
def roles(pairs):
 batch([(k,base/'inbox'/k,p,'gpt-6.3-astra','high') for k,p in pairs])
if __name__=='__main__':
 batch([(k,base/'source',role+'。请读 task.md 后完成。','gpt-6.3-astra','high') for k,role in [('Source1','独立提取各论文物理问题、适用域、误差和真值，核对五行立项条件，量化证据，特别审查独立核验能否闭合'),('Source2','独立从最强正确完整表示、通用求解器和已知结论出发，找最短完整解，区分自动产物和实际新判断，优先检验共同物理约定和可识别性')]])
