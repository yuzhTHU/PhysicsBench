"""Aggregate direct W50–W74 and shared costs, deduplicated by response ID."""
import argparse,csv,io,itertools,json,sys,collections
from pathlib import Path
if not __debug__:raise RuntimeError('请去掉 -O')
root=Path(__file__).resolve().parents[1]
reports=root/'统计与复核'
ledger=root/'实验记录/records'
def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def csv_bytes(rows):
 buf=io.StringIO(newline='')
 w=csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator='\n')
 w.writeheader();w.writerows(rows)
 return buf.getvalue().encode('utf-8-sig')
def calc():
 waves=['W'+str(i) for i in range(50,75)]
 direct=read(ledger/'响应.csv')
 shared=read(ledger/'全程调度与开发.csv')
 allrows=direct+shared
 assert len({x['response_id'] for x in allrows})==len(allrows)
 assert set(r['轮次'] for r in direct)==set(waves) and all(r['轮次']=='全程' for r in shared)
 keys=['未缓存输入','输出','未缓存加输出','缓存输入','含缓存总量','输出中推理']
 for r in allrows:
  for k in keys:r[k]=int(r[k])
  assert r['未缓存输入']+r['输出']==r['未缓存加输出']
  assert r['缓存输入']+r['未缓存加输出']==r['含缓存总量']
 def amount(rows,k='未缓存加输出'):return sum(r[k] for r in rows)
 def select(rows,names):return [r for r in rows if r['阶段'] in names.split()]
 stages='选文 改题 参考 量表'
 def line(group,name,rows):
  return {'归属':group,'环节':name,'响应数':len(rows),**{k:amount(rows,k) for k in keys},'每题未缓存加输出':f'{amount(rows)/50:.2f}'}
 stages_detail=[line('直接',s,select(direct,s)) for s in [*stages.split(),'作答','双评','每轮主控','自动审批']]
 stages_detail +=[line('共用',s,select(shared,s)) for s in ['外层调度','自动审批','辅助开发']]
 assert sum(x['未缓存加输出'] for x in stages_detail)==amount(allrows)
 def breakdown(a):
  return [amount(select(a,s)) for s in (stages,'作答','双评','每轮主控','自动审批')]
 details=[]
 combined=read(root/'50题成绩.csv')
 for w in waves:
  a=[r for r in direct if r['轮次']==w]
  cost=breakdown(a)
  assert sum(cost)==amount(a)
  assert cost[0]==sum(float(x['构造均摊']) for x in combined if x['题号'].split('/')[0]==w)
  details.append(dict(轮次=w,构造=cost[0],四模型作答=cost[1],匿名双评=cost[2],主控=cost[3],自动审批=cost[4],直接合计=amount(a),每题构造=cost[0]/2,每题直接合计=amount(a)/2))
 assert max(d['每题构造'] for d in details)<=50000
 summary=[line('合计',name,rows) for name,rows in [('正式50题直接消耗',direct),('全程共用开销',shared),('含共用开销合计',allrows)]]
 def table(name,rows):
  return f"|{name}|{amount(rows,'未缓存输入'):,}|{amount(rows,'输出'):,}|{amount(rows):,}|{amount(rows)/50:,.2f}|"
 lines=['# PhysicsBench 50 题的 token 消耗','',
 f"**每题直接消耗 {amount(direct)/50:,.0f} token，计入共用开销后为 {amount(allrows)/50:,.0f} token。** 其中八岗构造平均每题 {breakdown(direct)[0]/50:,.0f} token，最高一轮每题 {max(d['每题构造'] for d in details):,.0f} token。",'',
 '按未缓存输入加输出统计。推理 token 已包含在输出中。25 轮每轮两题，同一轮共享的输入按两题均摊。','','## 1. 总量与每题平均','','|统计范围|未缓存输入|输出|合计 token|平均每题|','|---|---:|---:|---:|---:|',
 table('50 题直接消耗',direct),table('共用开销',shared),table('**合计**',allrows),'',
 '直接消耗由 W50 至 W74 各岗位的响应逐条归集。共用开销包括外层调度、全程自动审批和辅助开发，覆盖前期校准与正式测试。第二种口径把这笔开销全部分摊给正式 50 题。','',
 '## 2. 各环节消耗','','|环节|未缓存输入|输出|合计 token|平均每题|','|---|---:|---:|---:|---:|']
 for name,a in [('八岗构造',select(direct,stages)),('四模型解题',select(direct,'作答')),('逐卷匿名双评',select(direct,'双评')),('每轮主控',select(direct,'每轮主控')),('轮内自动审批',select(direct,'自动审批')),('外层调度',select(shared,'外层调度')),('共用自动审批',select(shared,'自动审批')),('辅助开发',select(shared,'辅助开发'))]:
  lines.append(table(name,a))
 lines+=['','## 3. 八岗构造明细','','|构造步骤|未缓存输入|输出|合计 token|平均每题|','|---|---:|---:|---:|---:|']
 for k in stages.split():lines.append(table({'选文':'Source · 选文','改题':'Problem · 改题','参考':'Answer · 参考解','量表':'Grading · 评分标准'}[k],select(direct,k)))
 lines+=['',f"最后六题（W72 至 W74）直接消耗 {sum(x['直接合计'] for x in details[-3:]):,} token，平均每题 {sum(x['直接合计'] for x in details[-3:])/6:,.0f} token。",'',
 '## 4. 缓存与复核','',f"按含缓存口径，正式 50 题直接用量为 {amount(direct,'含缓存总量'):,} token，计入共用开销后为 {amount(allrows,'含缓存总量'):,} token。两份原始台账共 {len(allrows):,} 个独立响应编号。", '',
 '[分项表](统计与复核/Token分项.csv) · [逐轮表](统计与复核/Token逐轮.csv) · [汇总表](统计与复核/Token汇总.csv) · [直接台账](实验记录/records/响应.csv) · [共用台账](实验记录/records/全程调度与开发.csv) · [统计代码](实验代码/token统计.py)']
 return {reports/'Token分项.csv':csv_bytes(stages_detail),reports/'Token逐轮.csv':csv_bytes(details),reports/'Token汇总.csv':csv_bytes(summary),root/'Token消耗.md':('\n'.join(lines)+'\n').encode()}
if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--check',action='store_true',help='比对已有表，不写文件')
 args=parser.parse_args()
 for p,b in calc().items():
  if args.check:assert p.read_bytes()==b,p
  else:p.write_bytes(b)
 print('Token 汇总、分项、逐轮及说明核对完成。')
