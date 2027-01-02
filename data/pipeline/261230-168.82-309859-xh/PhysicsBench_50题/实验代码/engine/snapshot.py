"""Rebuild the offline report from completed decision files. No API calls."""
import math,io,contextlib,hashlib,csv,json,time,statistics as st,zipfile,subprocess
from pathlib import Path
from account import account,write
from quota import here as root
from run import hashes
from incident import accepted
from verify_packs import check
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def avg(v):
 v=[x for x in v if x is not None]
 return st.mean(v) if v else None
def val(x):return '—' if x is None else f'{x:.2f}'
def pooled(scores):
 if not scores:return None
 script="""const fs=require('fs'),db=new Map(),store=(k,v)=>db.set(k,v),load=k=>db.get(k);
 eval(fs.readFileSync('engine/base/frozen/grading.js','utf8'));
 let result=eval(load('newfit'))(JSON.parse(process.argv[1]));
 console.log(JSON.stringify(result.a>0&&!result.sep&&Number.isFinite(result.d)?result.d:null))"""
 return json.loads(subprocess.check_output(['node','-e',script,json.dumps([avg(x) for x in zip(*scores)])],cwd=root))
def checkrun(w,t):
 p=w/t;seal=read(p/'frozen.json');std=root/'engine/base'
 assert hashes(p/'public')==seal['public'] and hashes(p/'frozen')==seal['files']
 assert all(sha(f)==sha(p/f.relative_to(std)) for f in std.rglob('*') if f.is_file())
 assert sha(p/'results.json')==read(w/'decision.json')['hash'][t]
 with contextlib.redirect_stdout(io.StringIO()):check(p)
 for i in range(4):
  job=read(w/'jobs'/f'Solve{i}{t}'/'job.json')
  assert job['start']>=seal['at'] and job['initial']==seal['public']
  assert job['cmd'][-1]==(p/'frozen/solver.txt').read_text()
 return seal['at']
def verify(w,seen):
 a=read(w/'audit.json');jobs=w/'jobs'
 assert len(a)==33 and all(accepted(w,j,v) for j,v in a.items())
 for j,v in a.items():
  assert v['thread'] not in seen
  seen.add(v['thread'])
 def when(j,s):return read(jobs/j/'job.json')[s]
 before,after=[read(w/f'删项{k}.json') for k in ('选文','改后')]
 assert before['result']==after['result']
 for f in [before,after]:
  for n,h in f['hash'].items():assert sha(root/n)==h,(w,n)
 assert when('Control','end')<=before['at']<=when('Source1','start')
 for j in ['Source1','Source2','Problem2']:
  item=read(w/f'partial-{j}.json');assert item['sha']==sha(jobs/j/'reply.md')
  assert when(j,'end')<=item['at']<=(when('Problem1','start') if j.startswith('Source') else after['at'])
 assert when('Problem1','end')<=when('Problem2','start') and after['at']<=min(when(j,'start') for j in ('Answer1','Answer2'))
 assert max(when(j,'end') for j in ('Answer1','Answer2'))<=when('Grading1','start') and when('Grading1','end')<=when('Grading2','start')
 return before['result']
def main():
 complete=sorted([f.parent for f in root.glob('W*/decision.json')],key=lambda w:int(w.name[1:]))
 items=[];pairs=[];marks=[];screen=[];seen=set();topos=set()
 tmp=root/'records/papers.tmp';out=root/'公开题面包.zip'
 with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
  for w in complete:
   d=read(w/'decision.json');batch=read(w/'round.json')['batch'];c=read(w/'cost.json')
   built=(sum(c.values())-c['Control'])/2;assert built<=50000
   scores=verify(w,seen);configs=read(w/'config.json')
   pairs.append([w.name,batch,*d['edi'],d['mean'],d['above'],d['clear'],built,c['Control']/2,round((d['at']-read(w/'jobs/Control/job.json')['start'])/60,1)])
   for i,t in enumerate('AB'):
    checkrun(w,t);p=w/t;res=read(p/'results.json');o=res['all']
    key=w.name+'/'+t;cfg=configs[t];geom=(cfg['geom'],cfg['legs'],cfg['branch'])
    assert geom not in topos;topos.add(geom)
    for f in (p/'public').iterdir():z.write(f,key+'/'+f.name)
    ed=o.get('d') if o['valid'] else None
    assert ed==d['edi'][i] and o['Y']==d['scores'][i]
    flags=[]
    for r in res['rows']:
     m=r['m'];j=f'Solve{m}{t}';ans=w/'jobs'/j/'output/answer.txt'
     n=ans.stat().st_size if ans.exists() else 0
     reason='缺交' if (p/'no_submission'/str(m)).exists() else ('平台中断' if read(w/'jobs'/j/'job.json')['rc'] else ('短卷待查' if n<500 else ''))
     if reason:flags.append(str(m)+reason)
     marks.append([key,r['model'],r['r1'],r['r2'],r['a'],r['b'],r['rated'],r['flag'],n,reason,r['note1'],r['note2']])
    items.append([key,batch,*o['Y'],ed,o['status'],bool(ed and ed>170),o['joint'],','.join(flags),o['a'],o['info'],o['gap'],*geom,cfg['old'][16],built])
    for who in ['Source1','Source2','Problem2']:
     g=read(w/f'partial-{who}.json')['rows'][t];tests=scores[t]['tests']
     screen.append([key,who,*[g['points'][k] for k in 'GMHBRDSA'],*[g['codes'][k] for k in 'GMHBRDSA'],*[tests[k]['count'] for k in ('coarse','drop_far_single','drop_lower_single','drop_pulse_single','drop_pulse_double','free_exchange','witness_only')],*o['Y'][1:]])
 tmp.replace(out)
 write(root/'逐题.csv','题号 阶段 Luna Sol 6Astra 6.3Astra EDI 识别状态 严格大于170 原联合达标 异常 斜率 信息量 末两档差值 拓扑 反射 标定 副本数 构造均摊',items)
 write(root/'逐轮.csv','轮次 阶段 A_EDI B_EDI 算术平均 超170题数 双题完整 构造每题 独立主控每题 分钟',pairs)
 write(root/'逐卷双评.csv','题号 模型 档码甲 档码乙 得分甲 得分乙 双评均分 分歧标记 字节 异常 理由甲 理由乙',marks)
 write(root/'部分解与删项.csv','题号 环节 '+' '.join(p+k for p in ['预测','档码'] for k in 'GMHBRDSA')+' 粗网格 删远孔单填 删低孔单填 删额外孔单填 删额外孔双填 自由交换 仅保留独检 实测Sol 实测6 实测6.3',screen)
 summary(items,pairs,marks,screen,len(seen))
def summary(items,pairs,marks,screen,threads):
 rec=root/'records';n=len(items);report=[]
 def line(*args):report.extend(args)
 a=account();cost=a['totals']
 week=(rec/'week.csv').read_text().splitlines()
 cut=next((i for i,s in enumerate(week) if s.endswith(',W72_resume')),len(week))
 spans=[rows for rows in (week[:cut],week[cut:]) if rows]
 windows='，'.join(f"第{i}个计量窗口从 {rows[0].split(',')[1]}% 到 {rows[-1].split(',')[1]}%" for i,rows in enumerate(spans,1))
 expanded=(rec/'expand.json').exists();stop=(rec/'weekly-stop.json').exists()
 ne=sum(r[1]=='扩测' for r in items)
 line('# PhysicsBench 从 W49 起的独立双题实验','',f'更新于 {time.strftime("%F %T")}。已完成 {n-ne} 道探索题和 {ne}/50 道扩测题。周用量按窗口分列，{windows}。')
 if stop:line('已到本周用量边界，后续模型调用停止。未完成双评或复核的题目不计为低分。')
 if expanded:
  e=read(rec/'expand.json');line(f'W{e["basis"]} 触发扩测，独立样本自 W{e["start_round"]} 起计。')
 else:line('尚未开启扩测。首个两题都有有效 EDI、答卷无缺交或平台中断且各至少 500 字节、平均至少 168 并有一题严格超过 170 的轮次，触发下一轮开始扩测。')
 if len(spans)==2:line('W71 结束时首个窗口用完，后续在新的可用额度下从 W72 开始续跑，保留原有 44 道扩测题全部成绩。')
 line('','## 难度与得分','','主要指标为有效逐题 EDI 的算术平均。合并拟合先平均四档卷分，再调用原拟合器。单独报告外推和无法识别的题目。探索轮根据成绩调整选项，不计入 50 题。','','|样本|有效/全部|平均 EDI|合并拟合|>170|外推|原联合达标|Luna|Sol|6 Astra|6.3 Astra|6.3 满分|','|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
 for label,rs in [('探索',[r for r in items if r[1]=='校准']),('扩测',[r for r in items if r[1]=='扩测']),('原 44 题',[r for r in items if r[1]=='扩测' and int(r[0].split('/')[0][1:])<=71]),('续跑',[r for r in items if int(r[0].split('/')[0][1:])>=72]),('完整卷探索',[r for r in items if r[1]=='校准' and not r[10]]),('完整卷扩测',[r for r in items if r[1]=='扩测' and not r[10]])]:
  if not rs:continue
  valid=[r[6] for r in rs if r[6] is not None]
  cells=[label,str(len(valid))+'/'+str(len(rs)),val(avg(valid)),val(pooled([r[2:6] for r in rs])),sum(r[8] for r in rs),sum(r[7]=='外推' for r in rs),sum(r[9] for r in rs),*[val(avg(r[j] for r in rs)) for j in range(2,6)],sum(r[5]==100 for r in rs)]
  line('|'+'|'.join(map(str,cells))+'|')
 line('','完整卷行排除缺交、平台中断和小于 500 字节的卷所在的题目，仅作敏感性检查。原联合指标要求 EDI 位于 170 至 175，斜率至少 0.15，信息量至少 0.005，最高两档相差至少 15 分。','','|题号|阶段|Luna|Sol|6 Astra|6.3 Astra|EDI|状态|','|---|---|---:|---:|---:|---:|---:|---|')
 for r in items:line('|'+'|'.join([*r[:2],*[val(x) for x in r[2:7]],r[7]+' '+r[10]])+'|')
 line('','## 筛查与校准','','每轮用新主控会话，依据候选机理、两种删项的数值影响和最近两轮得分摘要选择题对。选文、改题、参考和评分标准各保留两个独立岗位。四档在新目录独立闭卷作答，保留原 medium 预算，交卷后随机匿名、两名新评委分别按十项 0/1/2 档打分。双评分歧不改变两人均分。')
 if items:
  post=[s for s in screen if s[1]=='Problem2']
  line('',f'已检查 {threads} 个不同的角色会话和 {len(marks)*2} 个匿名评分包。{sum(m[7] for m in marks)} 份答卷触发分歧标记。{sum(r[5]==100 for r in items)} 题的 6.3 Astra 得到满分。漏项原因须由交卷内容和计算证据确认，低分本身不能证明独立核验后仍有漏项。','',f'含校准题，改题后盲审预测 Sol 和 6 Astra 平均 {val(avg(r[8] for r in post))} 和 {val(avg(r[9] for r in post))}，实测 {val(avg(r[3] for r in items))} 和 {val(avg(r[4] for r in items))}。固定角下保持局部干涉系数却漏算单填的反例，在 14 个输出中平均有 {val(avg(r[-4] for r in post))} 个超出 0.5% 相对容差。')
 line('','部分解表中的 G、M、H、B、R、D、S、A 依次为通用解、标准法部分解、最强未完解、可信误解、首次物理纠正、再次独立核验、Sol 预估和 6 Astra 预估。预测不进入正式计分。两次删项实验分别在选文和改题后运行，保留原始向量与哈希。','',
 '## 成本与范围','',f'按未缓存输入加输出计。截止 {a["last_utc"]}，全部已记录调用共 {cost["总计"][4]:,}，含缓存总计 {cost["总计"][5]:,}。用量含进行中及未成题的调用，最终汇报本身可能尚未落盘。周额度取平台遥测，不将 token 换算为周用量。')
 if n:
  line('',f'每轮两题共享构造包。八个构造岗位按题对均摊每题 {avg(r[-1] for r in items):,.0f}，最高一轮每题 {max(r[-1] for r in items):,.0f}。另计独立主控、外层调度、自动审批、辅助开发。')
  line('','|阶段|未缓存输入加输出总量|按完成题数摊销|','|---|---:|---:|')
  for k in ['构造','辅助开发','作答','双评','每轮主控','外层调度','自动审批','总计']:line(f'|{k}|{cost[k][4]:,}|{cost[k][4]/n:,.0f}|')
 line('','动力学基于 [XXZ 自旋链前沿](https://arxiv.org/abs/2612.05902)，联合测量借鉴[对称扇区](https://arxiv.org/abs/2103.07443)、[多体置换网络](https://arxiv.org/abs/quant-ph/0308008)和[多副本测量](https://arxiv.org/abs/quant-ph/0401067)。多孔制备、局部反射和重标定为本次自拟。实验在同一动力学族内改变拓扑、反射范围和标定读数，无法据此推断跨领域或不同论文总体的难度。','',
 '逐题.csv 记录全部分数与拟合状态，逐轮.csv 记录构造成本和展开条件，逐卷双评.csv 保留两位评委各自的理由。公开题面包仅含已完成题目的考试说明和题面。')
 (root/'实验报告.md').write_text('\n'.join(report)+'\n')
 print('completed',n,'of50',ne,'threads',threads)
if __name__=='__main__':main()
