"""PGC-Bench local file protocol for six closed-book runs; no network client."""
import json,tempfile,re,shutil,sys,subprocess,datetime
from pathlib import Path
import pgc

def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()

def run(inputs,dest,label,profile,command):
    pgc.need(re.fullmatch('[a-zA-Z0-9][A-Za-z0-9._-]*',label),'无效作答代号')
    pgc.need(command and Path(command[0]).is_absolute(),'请指定可信模型包装器的绝对路径')
    pgc.need(profile.strip(),'请注明模型版本、工具、上下文与资源限制')
    pgc.need(not dest.resolve().is_relative_to(inputs.resolve()),'运行记录请单独存放')
    pgc.need(not inputs.is_symlink() and inputs.is_dir(),'需要独立的公开输入目录')
    manifest=inputs/'manifest.json'
    pgc.need(manifest.is_file() and not manifest.is_symlink(),'缺公开包清单')
    expected=pgc.read(manifest)['files']
    keys=[pgc.code(p.name) for p in sorted(inputs.iterdir()) if p.name not in ('.DS_Store','manifest.json')]
    pgc.need(len(keys)==6,'仅接收六道公开题')
    hashes={}
    for k in keys:
        hashes[k]=pgc.tree(inputs/k)
        pgc.need({'instructions.md','question.md','inputs.md'}<=set(hashes[k]),'请使用本批冻结的公开目录')
        pgc.need(not any(s.startswith('private/') or s in ('card.json','report.md','reference.md','form.json') for s in hashes[k]),'误放私有材料')
    pgc.need(hashes==expected,'公开包内容与清单不一致')
    track=dest/'logs'/label
    answers=dest/'答卷'/label
    pgc.need(not track.exists() and not answers.exists(),'代号已存在，禁止覆盖或自动重交')
    track.mkdir(parents=True);answers.mkdir(parents=True)
    pgc.write(track/'protocol.json',dict(start=now(),participant=label,settings=profile,files=hashes))
    missing=[]
    for key in keys:
        with tempfile.TemporaryDirectory() as temp:
            cwd=Path(temp)
            for s,h in hashes[key].items():
                p=cwd/s;p.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(inputs/key/s,p)
                pgc.need(pgc.digest(p)==h,'输入变化 '+s)
            start=now()
            result=subprocess.run(command,cwd=cwd,stdin=subprocess.DEVNULL,capture_output=True,shell=False)
            out=result.stdout
            try:report=out.decode('utf-8-sig')
            except UnicodeDecodeError:report=''
            valid=bool(result.returncode==0 and report.strip() and '\x00' not in report)
            (track/(key+'.stderr')).write_bytes(result.stderr)
            if valid:(answers/(key+'.md')).write_bytes(report.encode())
            else:
                (track/(key+'.unsubmitted')).write_bytes(out)
                missing.append(key)
            pgc.write(track/(key+'.json'),dict(start=start,end=now(),rc=result.returncode,
                        output_sha256=pgc.sha(out),report_sha256=pgc.sha(report.encode()) if valid else None,submitted=valid,files=hashes[key]))
    return dict(submitted=6-len(missing),missing=missing,label=label,records=str(track))

