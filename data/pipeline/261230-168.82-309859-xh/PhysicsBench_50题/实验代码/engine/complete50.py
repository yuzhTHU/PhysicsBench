"""Close the W50-W74 sample. Read-only with respect to all candidate, answer and score files."""
import os,sys,json,hashlib,zipfile,csv,statistics as st,collections
from pathlib import Path
from analysis import csvread,root,get
from finish import done,pack
from evidence import evidence
from account import write
from quota import latest
rec=root/'records'
def check(condition):
 if not condition:raise ValueError('incomplete sample')
def average(items,field):
 return st.mean(float(r[field]) for r in items if r[field])
def ids(items):return '、'.join(x['题号'] for x in items)
def fmt(items):
 return '|'+'|'.join(str(a) for a in items)+'|'
def close():
 check((root/'W74/decision.json').is_file() and not (root/'W75').exists())
 check('50-item sample complete' in (rec/'campaign.log').read_text().splitlines()[-1])
 done();evidence()
 rows=csvread(root/'逐题.csv');items=[r for r in rows if r['阶段']=='扩测']
 expected=[f'W{w}/{t}' for w in range(50,75) for t in 'AB']
 assert [r['题号'] for r in items]==expected
 assert len(rows)==52 and len(get(rec/'replay.json'))==52 and not (rec/'weekly-stop.json').exists()
 assert get(rec/'replay.json')[:46]==get(rec/'at44/replay.json')
 assert rows[:46]==csvread(rec/'at44/逐题.csv')
 assert len(csvread(root/'逐卷双评.csv'))==208
 assert len(csvread(root/'部分解与删项.csv'))==52*3
 tags={r['题号']:r for r in csvread(rec/'判断.tsv','\t')}
 assert all(k in tags for k in expected)
 assert len(set(hashlib.sha256((root/k/'public/question.txt').read_bytes()).hexdigest() for k in expected))==50
 clean=[r for r in items if not r['异常']]
 added=items[44:]
 keep=[i for i in clean if i['原联合达标']=='True']
 def high(i):return bool(i['EDI']) and float(i['EDI'])>170
 def tag(i):return tags[i['题号']]['复核分类']
 def miss(i):return tag(i)=='独检后仍漏项'
 def full(i):return float(i['6.3Astra'])==100
 def scoreline(label,rs):
  return fmt([label,len(rs),f"{average(rs,'EDI'):.2f}",sum(map(high,rs)),sum(i['原联合达标']=='True' for i in rs),*[f'{average(rs,s):.2f}' for s in ('Luna','Sol','6Astra','6.3Astra')],sum(map(full,rs)),sum(map(miss,rs))])
 for i in items:
  assert high(i)==(i['严格大于170']=='True') and (tag(i)=='满分')==full(i)
 write(root/'扩测50题成绩.csv',' '.join(items[0])+' 核验分类 判定证据',[list(i.values())+[tag(i),tags[i['题号']]['证据摘要']] for i in items])
 bad=[r for r in items if r['异常']]
 count=lambda s:sum(s in r['异常'] for r in items)
 week=(rec/'week.csv').read_text().strip().splitlines()
 j=next(i for i,r in enumerate(week) if r.endswith(',W72_resume'))
 assert week[:j]==(rec/'at44/week.csv').read_text().strip().splitlines()
 usage=csvread(rec/'响应.csv')
 new=[r for r in usage if r['轮次'] in ['W72','W73','W74']]
 values=[float(r['构造均摊']) for r in added]
 assert max(values)<=50000
 stages=['选文','改题','参考','量表','每轮主控','作答','双评','自动审批']
 def tokens(stage):return sum(int(r['未缓存加输出']) for r in new if r['阶段']==stage)
 assert sum(tokens(s) for s in stages[:4])==sum(values)
 meta=get(rec/'account.json')['totals']
 assert all(r['EDI'] for r in items)
 l=['# PhysicsBench 50 题扩测结果与工作流','',
 f"**W50 至 W74 已完成 50/50。平均 EDI {average(items,'EDI'):.2f}，{sum(map(high,items))} 题严格超过 170。** W49 的两道校准题单独保留。原 44 道题的档码重算结果、逐题分数和 EDI 均与续跑前一致。", '',
 '|样本|题数|平均 EDI|>170|原联合达标|Luna|Sol|6 Astra|6.3 Astra|6.3 满分|独检后漏项|','|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|',
 scoreline('全部扩测',items),scoreline('四档完整交卷',clean),scoreline('原 44 题',items[:44]),scoreline('补齐 6 题',added),'',
 f"主结果保留所有题。按封题前的规则，敏感性分析排除 {count('缺交')} 次缺交、{count('中断')} 次平台中断及 {count('短卷')} 次短卷涉及的 {len(bad)} 道题。W55/B 同时有两种情况。完整交卷指四档均提交且无上述标记，允许未解全和实质零分。W73/A 的 Luna 仅交 382 字节的未解说明，W73/B 有公式但把联合投影当作单份算符，两份均由两位评委独立给零分，只有前者触发短卷标记。", '',
 '完整卷中符合原联合门槛的题目有 '+'、'.join('['+r['题号']+']('+r['题号']+'/public/question.txt)' for r in keep)+'。该门槛同时检查 EDI 范围、斜率、信息量和最高两档分差。','',
 '## 最后六题','','|题号|EDI|Luna|Sol|6 Astra|6.3 Astra|核对结果|','|---|---:|---:|---:|---:|---:|---|']
 for r in added:
  k=r['题号'];l.append(fmt(['['+k+']('+k+'/public/question.txt)',f"{float(r['EDI']):.2f}",*[r[v] for v in ('Luna','Sol','6Astra','6.3Astra')],tags[k]['证据摘要']]))
 l+=['','## 主要发现','',
 f"与 W46 至 W48 六题的 Sol 43.85、6 Astra 60.21 和 6.3 Astra 80.42 相比，本次两档中间模型的平均分较低，6.3 Astra 的均分变化较小。{sum(map(miss,items))} 份 6.3 Astra 答卷独立查验了真实干涉，仍漏掉其他同阶贡献。其中有 {sum(map(miss,clean))} 份来自四档完整作答的题目。这里按两位评委的具体意见和答卷记录归类，独检并不保证已全面自纠。符号、索引、归一化错误和未完成核验分别列出。",'',
 '核验实例可看 [W70/B 原卷](W70/jobs/Solve3B/output/answer.txt)。最优角下的成功率参考为 0.411860。删去三远孔单填后为 0.277265，与答卷一致。角度也由 2.47268 变为卷中的 2.48823。其余可复现的例子见[单填数值核对](单填数值核对.csv)，只核对这两个观测量。','',
 '该批次在同一 XXZ 动力学族内改变制备、置换、反射和校准。题位与物理设置未独立随机，控制器会根据近期结果选择题对，不能将均值外推到不同论文总体，也不能将得分变化单独归因于某一项设计。','',
 '## 运行与用量','',
 f"首个周计量窗口显示从 48% 到 100%，本次续跑所在窗口从 {week[j].split(',')[1]}% 到 {week[-1].split(',')[1]}%。百分比为平台读数，可能含同时段其他活动。新增三轮的八岗构造平均每题 {st.mean(values):,.0f} token，最高一轮每题 {max(values):,.1f}。50 道扩测题的八岗构造平均每题 {average(items,'构造均摊'):,.0f}，最高 {max(float(r['构造均摊']) for r in items):,.0f}。两题共享部分输入，按题对均摊。", '',
 f"可直接归属于 W72 至 W74 的岗位共 {sum(int(r['未缓存加输出']) for r in new):,} token。全程含 W49 校准、开发、外层调度及自动审批，按 52 题摊销约 {meta['总计'][4]/52:,.0f} token/题。均采用未缓存输入加输出，截点与明细见[费用复核](成本与复核.md)。",'']
 old=(rec/'at44/结果与工作流.md').read_text()
 proc=old[old.index('## 可复用流程'):old.index('6. 以双题为单位')]
 l+=[proc+'6. 八岗构造预算按双题共用输入均摊，每题不超过 50,000 token。主控与自动审批分开核算。全部扩测完成即停。','','## 交付文件','',
 '- [扩测题面 50 题](扩测题面包.zip)、[仅扩测的逐题成绩](扩测50题成绩.csv)、[逐卷双评](逐卷双评.csv)',
 '- [实验报告](实验报告.md)、[扩测诊断](扩测诊断.md)、[部分解与删项](部分解与删项.csv)、[运行记录](操作记录.md)',
 '- [含校准的 52 题](公开题面包.zip)、[逐题分数和拟合状态](逐题.csv)、[逐轮成本](逐轮.csv)',
 '','本地复算使用 node engine/rescore.js。独立复算只读取封存的评卷、映射和拟合脚本。完整费用重建还需要原机的会话元数据。']
 (root/'结果与工作流.md').write_text('\n'.join(l)+'\n')
 print('Verified 50, unchanged 44, clean',len(clean),'new costs',values,'anomalies',ids(bad))
def archive():
 manifest=root/'复核清单.sha256'
 with manifest.open('w') as f:
  for p in sorted(root.rglob('*')):
   if not p.is_file() or p.is_symlink() or p==manifest or (p.suffix=='.pyc' and 'jobs' not in p.parts) or p.name.endswith('.tmp'):continue
   print(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(root)),file=f)
 pack()
 with zipfile.ZipFile(root.parent/(root.name+'_50题完整复核.zip')) as z:
  for l in manifest.read_text().splitlines():
   h,path=l.split('  ',1)
   assert hashlib.sha256(z.read(root.name+'/'+path)).hexdigest()==h
 print('Every packaged file matches SHA-256 manifest')
if __name__=='__main__':
 close()
 if '--pack' in sys.argv:archive()
