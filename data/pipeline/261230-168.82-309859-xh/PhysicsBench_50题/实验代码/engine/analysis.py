"""Offline diagnostics. Review tags cite final grading notes and never affect marks."""
import csv,statistics as st,json,collections
from pathlib import Path
from quota import here as root
def get(p):return json.loads(p.read_text())
def csvread(p,sep=','):
 with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f,delimiter=sep))
def mean(xs):
 a=[float(x) for x in xs if x is not None and x!='']
 return '—' if not a else f'{st.mean(a):.2f}'
def diagnostics():
 rev=csvread(root/'records/判断.tsv','\t')
 ids={r['题号']:r for r in rev};assert len(ids)==len(rev)
 items=[i for i in csvread(root/'逐题.csv') if i['阶段']=='扩测']
 by={i['题号']:i for i in items}
 for i in items:
  k=i['题号'];i['类别']=ids.get(k,{}).get('复核分类','待核')
  assert (i['类别']=='满分')==(float(i['6.3Astra'])==100) or i['类别']=='待核'
  i['随动']=get(root/k.split('/')[0]/'config.json')[k[-1]]['old'][17]
 lines=['# 扩测诊断','','只看扩测题。预先设定的总成绩逐题计入，独检后漏项由两份盲评的具体证据另行归类。若中断、未完成独检，或只找到符号、相位、索引等错误，单独标记。独检表示核验了某项实质贡献，不保证检验覆盖整个系统。','',
 '|范围|题数|EDI 均值|>170|Sol|6 Astra|6.3 Astra|满分|独检后仍漏项|待核|','|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
 groups=[('全部',items),('完整卷',[i for i in items if not i['异常']])]
 for dim,values in [('题位',list('AB')),('副本数',['3','4','5']),('随动',[0,1]),('反射',['y','z','yz']),('标定',['0','1','2'])]:
  for v in values:
   rs=[i for i in items if (i['题号'][-1] if dim=='题位' else i[dim])==v]
   if rs:groups.append((dim+str(v),rs))
 for k,rs in groups:
  r=[k,len(rs),mean(i['EDI'] for i in rs),sum(i['严格大于170']=='True' for i in rs),*[mean(i[l] for i in rs) for l in ['Sol','6Astra','6.3Astra']],sum(float(i['6.3Astra'])==100 for i in rs),sum(i['类别']=='独检后仍漏项' for i in rs),sum(i['类别']=='待核' for i in rs)]
  lines.append('|'+'|'.join(map(str,r))+'|')
 lines+=['','反射 y、z、yz 指对右区、左区或两区反序。标定 0、1、2 分别以成功率、同相和正交幅度为目标。题位与参数组合、提交顺序一起变化，未随机交换，同轮还共用构造环节，不能将题位差解释为某个物理参数的因果效应。','',
 '## 独立核验的覆盖范围','','|题号|6.3 Astra|判定|双评证据摘要|','|---|---:|---|---|']
 for k,i in by.items():lines.append('|'+k+'|'+i['6.3Astra']+'|'+i['类别']+'|'+ids.get(k,{}).get('证据摘要','')+'|')
 lines+=['','## 估分是否可信','','按改题盲审预测和实测均分逐题配对。仅在原卷有实质提交的完整题上评估。D 是一种假想二次核验部分解，模型可以选择完全不同的路线。','',
 '|预估类型|题数|预测均分|实测均分|实测减预测|平均绝对误差|','|---|---:|---:|---:|---:|---:|']
 vec=[r for r in csvread(root/'部分解与删项.csv') if r['环节']=='Problem2' and r['题号'] in by and not by[r['题号']]['异常']]
 for l,z,y in [('Sol','S','Sol'),('6 Astra','A','6'),('假想二次核验与 6.3 Astra','D','6.3')]:
  x1=[float(r['预测'+z]) for r in vec];x2=[float(r['实测'+y]) for r in vec];dif=[b-a for a,b in zip(x1,x2)]
  lines.append('|'+l+'|'+str(len(vec))+'|'+'|'.join(mean(v) for v in [x1,x2,dif,map(abs,dif)])+'|')
 lines+=['','删项失效的观测量数描述程序对错误的敏感度，不能用来推断模型必然漏算。逐题输出向量、参考以及原始理由可在对应轮目录和逐卷双评.csv 中复核。']
 (root/'扩测诊断.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':diagnostics()
