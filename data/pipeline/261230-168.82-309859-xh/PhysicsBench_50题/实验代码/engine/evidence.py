"""Read the existing counterfactuals and the submitted text only. No solver execution."""
from pathlib import Path
from analysis import root,csvread,get
from account import write
import re,zipfile
def evidence():
 items=[i for i in csvread(root/'逐题.csv') if i['阶段']=='扩测']
 tags={r['题号']:r['复核分类'] for r in csvread(root/'records/判断.tsv','\t')}
 rows=[]
 def match(s,x,j):
  good=[]
  for line,v in enumerate(s.splitlines(),1):
   for m in re.finditer(r'(?<![\d.])(?:0?\.\d{4,}|[12]\.\d{4,})(?:[eE][+\-]?\d+)?',v):
    if not re.search(r'F[+₊]\s*=\s*$' if j==0 else r'γ[*＊]?\s*=\s*$',v[:m.start()]):continue
    a=float(m[0])
    if abs(a/x-1)<=.005:good.append((abs(a/x-1),line,m[0]))
  return min(good) if good else None
 with zipfile.ZipFile(root/'扩测题面包.zip','w',zipfile.ZIP_DEFLATED) as z:
  for item in items:
   k=item['题号'];w,t=k.split('/')
   for name in ['exam.txt','question.txt']:
    p=root/w/t/'public'/name;z.write(p,k+'/'+name)
   if tags[k]!='独检后仍漏项':continue
   obj=get(root/w/'删项改后.json')['result'][t]['tests']
   ans=(root/w/'jobs'/('Solve3'+t)/'output/answer.txt').read_text()
   x=obj['exact']['value'];a=obj['drop_far_single']['value']
   m=[match(ans,a[j],j) for j in (0,7)]
   if all(m):
    found=[ans.splitlines()[o[1]-1] for o in m]
    print(k,[l[:90] for l in found])
    rows.append([k,*[v for j,o in zip((0,7),m) for v in [x[j],a[j],o[2],o[1],o[0]]]])
 write(root/'单填数值核对.csv','题号 完整成功率 删项成功率 交卷成功率 卷中行号F 删项与交卷相对差F 完整最优角 删项最优角 交卷角 卷中行号角 删项与交卷相对差角',rows)
 with zipfile.ZipFile(root/'扩测题面包.zip') as z:
  assert z.testzip() is None and len(z.namelist())==len(items)*2
  for name in z.namelist():
   p=Path(name)
   assert z.read(name)==(root/p.parent/'public'/p.name).read_bytes()
if __name__=='__main__':evidence()
