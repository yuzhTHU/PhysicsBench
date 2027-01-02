"""对照正式 50 题的原始匿名双评，只读回算，无模型调用。运行 python3 单评回算.py"""
from pathlib import Path
import csv, json, collections, subprocess
out=Path(__file__).resolve().parent
root=out.parents[1]
data=root/'实验记录'
def table(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def get(p):return json.loads(p.read_text())
def save(p,rows):
 with (out/p).open('w',encoding='utf-8-sig',newline='') as h:
  w=csv.writer(h);w.writerows(rows)
def check():
 usage=collections.Counter()
 u=table(data/'records/响应.csv')
 for r in u:
  if r['阶段']=='双评':usage[r['轮次'],r['角色']]+=int(r['未缓存加输出'])
 cases=table(root/'50题成绩.csv')
 inputs=[];cost=[];marks=[]
 for r in cases:
  q=r['题号'];w,t=q.split('/')
  z=get(data/q/'results.json')
  pos=[[None,None] for i in range(4)];rs=[[None,None,None,None] for i in range(4)]
  for k,v in get(data/q/'anon.json').items():
   i,j=v['m'],v['g']-1
   a,b,_=(data/w/'jobs'/k/'output/marks.tsv').read_text().strip().split('\t')
   assert a==v['blind'] and b==z['rows'][i]['r'+str(j+1)]
   rs[i][j]=b;rs[i][j+2]=z['rows'][i]['ab'[j]]
   pos[i][j]=usage[w,k]
   assert pos[i][j]>0
  cost.append(pos)
  marks.append(z['metrics'])
  inputs.append([q,rs,float(r['EDI']),int(r['原联合达标']=='True'),int(bool(r['异常'])),list(map(sum,zip(*pos)))])
 assert len(inputs)==50 and sum(sum(sum(c) for c in row) for row in cost)==sum(usage.values())
 program=(out/'组合拟合.js').read_text(encoding='utf-8')
 params=json.dumps({'input':inputs,'src':(data/'engine/base/frozen/grading.js').read_text()})
 result=json.loads(subprocess.check_output(['node','-e',program],input=params,text=True))
 for r,m in zip(result['by'],marks):
  for k,s in [('a','a'),('b','b'),('base','rated')]:assert abs(r[k]-m[s]['d'])<1e-9
 # A pooled refit of the mean of all random combinations is not an expected pooled EDI.
 for s in ['all','clean']:result[s]['rand'].pop('pooled')
 for band in result['bands']:band.pop('pooled')
 # Account for the second rating cost only on questions in the band.
 # Reuse the locked score fitter, mapping each of the 16 choices to the corresponding recorded call.
 grid=result.pop('grid')
 for band in result['bands']:
  total=0
  for vals,prices in zip(grid,cost):
   for mask,d in enumerate(vals):
    total+=sum(sum(p) if abs(d-170)<=band['w'] else p[(mask>>i)&1] for i,p in enumerate(prices))/16
  band['expectedTokenSaved']=sum(usage.values())-total
 result['all']['rand']['expectedTokenSaved']=sum(usage.values())/2
 (out/'汇总.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 heads='题号 交卷情况 双评EDI 只留甲 只留乙 甲减双评 乙减双评 单评最低 单评最高 16种中超过170的组合数 双评联合达标 16种中联合达标数 单评平均绝对偏差'.split()
 rows=[heads]
 for r,c in zip(result['by'],cases):
  rows.append([r['q'],c['异常'] or '完整',r['base'],r['a'],r['b'],r['a']-r['base'],r['b']-r['base'],r['lo'],r['up'],r['n'],r['joint'],r['jn'],r['mae']])
 save('逐题对照.csv',rows)
 print(result['score'],result['range'],result['cost'])
 for w in result['bands']:print(w['w'],w['regrade'],w['changed'],w['expectedTokenSaved'])
if __name__=='__main__':check()

