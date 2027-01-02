"""Rebuild a temporary run tree. No model or solver-submitted program is launched."""
from pathlib import Path
import argparse,csv,json,hashlib,shutil,subprocess,sys,tempfile,statistics,math,zipfile
root=Path(__file__).resolve().parents[1]
code=root/'实验代码'
stat=root/'统计与复核'
exe=root/'实验记录'
def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def fits():
    rows=[]
    for w in ('W87','W88','W89'):
        for t in 'AB':
            e=json.loads((exe/w/t/'results.json').read_text())['all']
            order=json.loads((exe/w/'config.json').read_text())[t]['order']
            rows.append((w+'/'+t,order,e))
    groups=[('四阶置换',[r for r in rows if r[1]==4]),('五阶置换',[r for r in rows if r[1]==5]),('全部六题',rows),('无零分短卷',[r for r in rows if r[2]['Y'][0]>0])]
    y=[[statistics.mean(z) for z in zip(*(r[2]['Y'] for r in group))] for name,group in groups]
    js="let m=require('./review/grade.js').metric;console.log(JSON.stringify(JSON.parse(require('fs').readFileSync(0,'utf8')).map(v=>m(v))))"
    f=json.loads(subprocess.check_output(['node','-e',js],input=json.dumps(y).encode(),cwd=code))
    return [dict(题组=name,题号=' '.join(r[0] for r in group),题数=len(group),Luna=u[0],Sol=u[1],Astra=u[2],强档=u[3],题组EDI=z['d'],Slope=z['a'],平均信息量=z['info'],逐题平均EDI=statistics.mean(r[2]['d']for r in group),超过170=sum(r[2]['high'] for r in group))for (name,group),u,z in zip(groups,y,f)]
def check(physics):
    if not __debug__: raise RuntimeError('请取消 Python 的 -O 参数')
    manifest=root/'复核清单.sha256'
    if manifest.is_file():
        for line in manifest.read_text(encoding='utf-8').splitlines():
            v,p=line.split('  ',1)
            assert hashlib.sha256((root/p).read_bytes()).hexdigest()==v,p
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        for d in [code,exe,stat]:
            shutil.copytree(d,p,dirs_exist_ok=True,ignore=shutil.ignore_patterns('.DS_Store','._*'))
        def run(*args):
            subprocess.run([sys.executable,'-B',*args],cwd=p,check=True)
        run('engine/check_trial.py',*(['--physics'] if physics else []))
        for name in ('逐题结果.csv','四档作答.csv'):
            assert read(p/name)==read(stat/name),name
        if physics:
            run('engine/selection.py')
            run('trace.py')
            trace=read(p/'强档物理复算.csv')
            archive=read(stat/'强档物理复算.csv')
            assert len(trace)==len(archive)==84
            for a,b in zip(trace,archive):
                for k in a:
                    assert a[k]==b[k] or math.isclose(float(a[k]),float(b[k]),rel_tol=2e-6,abs_tol=1.e-8),(k,a[k],b[k])
    assert read(stat/'题组拟合.csv')==[{k:str(v)for k,v in row.items()}for row in fits()]
    score=read(root/'6题成绩.csv')
    assert len(score)==6
    for a,b in zip(score,read(stat/'逐题结果.csv')):
        assert a['题号']==b['题号'] and float(a['EDI'])==float(b['最终EDI'])
        assert [float(a[k])for k in ('Luna','Sol','6Astra','6.3Astra')]==[float(b[k])for k in ('Luna','Sol','Astra','强档')]
    assert math.isclose(sum(float(i['流程token']) for i in score),1179905)
    public={str(x.relative_to(exe)):x for x in exe.glob('W*/[AB]/public/*.txt')}
    with zipfile.ZipFile(root/'6题题面.zip') as z:
        assert len(public)==12 and set(z.namelist())==set(public)
        for k,v in public.items():assert v.read_bytes()==z.read(k)
    print('六题、24 份答卷、题组拟合、题面包与 1,179,905 token 核对通过')
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--physics',action='store_true',help='追加预筛、两套物理算法和 84 个卷面读数复算')
    check(ap.parse_args().physics)
