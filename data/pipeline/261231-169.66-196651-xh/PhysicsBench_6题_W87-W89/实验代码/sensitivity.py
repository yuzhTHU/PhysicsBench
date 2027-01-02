"""Offline Luna-only sensitivity. Original scores and pass/fail results stay frozen."""
from pathlib import Path
import json,statistics,subprocess
from compare import read,emit
root=Path(__file__).resolve().parent
prev=root.parent/'直接交卷_6题'
previous=[float(x['Luna']) for x in read(prev/'全程逐题.csv')]
avg=statistics.mean(previous)
older=statistics.mean(float(x['Luna']) for x in read(prev.parent/'精简评卷_6题'/'全程逐题.csv'))
raw=read(root/'全程逐题.csv')
def fit(ys):
    return json.loads(subprocess.run(['node','-e',"""
    const {metric}=require('./review/grade.js');
    const ys=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
    process.stdout.write(JSON.stringify(ys.map(metric)))
    """],cwd=root,input=json.dumps(ys),text=True,capture_output=True,check=True).stdout)
def main():
    data=[]
    for r in raw:
        y=[float(r[k])for k in ['Luna','Sol','Astra','强档']]
        # One-variable sensitivity with no change to any outcome file.
        settings=[y[0],avg if y[0]==0 else y[0],older if y[0]==0 else y[0],avg,*previous]
        a=fit([[s]+y[1:]for s in settings])
        assert all(x['valid'] for x in a) and abs(a[0]['d']-float(r['首评EDI']))<1e-8
        data.append(dict(题号=r['题号'],Luna=y[0],实测EDI=a[0]['d'],仅零分替为上批Luna均分=a[1]['d'],
          仅零分替为上上批Luna均分=a[2]['d'],统一上批Luna均分=a[3]['d'],上批六份Luna逐一代入均值=statistics.mean(x['d']for x in a[4:])))
    emit(root/'Luna分数敏感性.csv',data)
    print('reference Luna',avg,older)
    for k in list(data[0])[2:]:
        print(k,round(statistics.mean(r[k] for r in data),4),sum(r[k]>170 for r in data))
if __name__=='__main__':main()
