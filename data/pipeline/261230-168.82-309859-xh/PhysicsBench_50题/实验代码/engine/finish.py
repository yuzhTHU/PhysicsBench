"""Offline close-out only. No question generation, grading or solver calls."""
import json,subprocess,statistics as st,zipfile,hashlib,csv
from pathlib import Path
from snapshot import main,root,read
from analysis import diagnostics,csvread
from quota import latest
from run import hashes
def done():
 rec=root/'records'
 main();diagnostics()
 subprocess.run(['node',root/'engine/rescore.js'],check=True)
 assert hashes(root/'engine/base')==hashes(root.parent/'PhysicsBench_W46至W48/engine/base')
 r=read(rec/'replay.json')
 p=[i for i in r if i['pair']];n=len(p);assert n>0
 meta=read(rec/'account.json');assert not meta['construction_diff'],meta['construction_diff']
 rows=csvread(root/'逐题.csv');assert len(rows)==n
 ep=[i for i in rows if i['阶段']=='扩测']
 assert len(ep)<=50
 completed={i['题号'].split('/')[0] for i in rows}
 pending=sorted(w for w in root.glob('W*') if w.is_dir() and w.name[1:].isdigit() and w.name not in completed)
 unpaired=[z for z in r if not z['pair']]
 un=[z for z in r if not z['q'].startswith('W49/') and z['d'] is not None]
 readouts=csvread(rec/'响应.csv')
 assert len(readouts)==len({r['response_id'] for r in readouts})
 used=meta['totals'];current=latest();flag=rec/'weekly-stop.json'
 work={'构造','作答','双评','每轮主控','外层调度','自动审批','辅助开发'}
 current_cost={k:used[k][4] for k in work};assert sum(current_cost.values())==used['总计'][4]
 overhead=sum(current_cost[k] for k in ['每轮主控','外层调度','自动审批'])
 partial=sum(int(i['未缓存加输出']) for i in readouts if i['轮次'] not in completed|{'全程'})
 prior=csvread(rec/'last.csv');cost=lambda tags:sum(float(r['每题未缓存输入加输出']) for r in prior if r['环节'] in tags)
 prior_over=cost(['主控','审批']);prior_all=cost(['含辅助开发'])
 built=st.mean(float(i['构造均摊']) for i in rows)
 first=read(root/'records/expand.json')['start_round']
 assert all(k=='W'+str(first+i) for i,k in enumerate(sorted(set(z['题号'].split('/')[0] for z in ep))))
 assert len(rows)==len(set(i['题号'] for i in rows))
 with zipfile.ZipFile(root/'公开题面包.zip') as z:
  assert z.testzip() is None and len(z.namelist())==n*2
  for i in rows:
   for k in ('exam','question'):
    a=i['题号']+'/'+k+'.txt'
    assert z.read(a)==(root/i['题号']/'public'/(k+'.txt')).read_bytes()
 status='完成 50 道扩测题' if len(ep)==50 else ('本周额度保护已触发' if flag.exists() else '进行中')
 ls=['# 成本与复核','',f'{status}。截至 {current[0]}，平台周额度已用 {current[1]:g}%。两题一轮，已完成 {n-len(ep)} 道校准题、{len(ep)} 道扩测题。']
 if pending:
  for w in pending:
   jobs=[read(j) for j in w.glob('jobs/*/job.json')]
   ls+=['',f'{w.name} 未闭合，共启动 {len(jobs)} 个岗位，其中 {sum(x.get("rc")==0 for x in jobs)} 个正常结束。未完成的岗位没有被补为零分，已完成答卷保留。']
 if unpaired:
  ls+=['','未闭合题对已有单题双评，单列如下。']
  for z in unpaired:ls.append(f'- {z["q"]} 四档 {z["y"]}，EDI {z["d"]}。')
  ls+=['',f'连同单列题在内，已获得有效 EDI 的扩测题为 {len(un)} 道，平均 {st.mean(i["d"] for i in un):.3f}。']
 ls+=['','## 从档码复算','',f'以 {len(r)*8} 份匿名评卷的原始十位档码重新计算 {len(r)*4} 份卷分及 {len(r)} 题 EDI，均匹配。评分脚本、统一规则、作答和评卷提示与 W46 至 W48 的基准文件逐字节相同。已完成题对检查 {n//2*33} 个不同岗位会话，包括控制器。公开包只含 {n} 份题面及其对应考试说明，已逐字节复核。','',
 '## 开销','',f'以下使用未缓存输入加输出口径。全程 {used["总计"][4]:,} token，含缓存总计 {used["总计"][5]:,}。其中未闭合题对可直接归属的岗位为 {partial:,}。全程外层调度、审批和初期开发按 {n} 题摊销。收尾回复本身不在截点内。','',
 '|项|W46 至 W48 每题|本次每题|变化|','|---|---:|---:|---:|']
 for k,old,new in [('八岗构造',cost(['八岗构造']),built),('构造及辅助开发',cost(['八岗构造','辅助开发']),built+current_cost['辅助开发']/n),('主控含调度',cost(['主控']),(current_cost['外层调度']+current_cost['每轮主控'])/n),('自动审批',cost(['审批']),current_cost['自动审批']/n),('主控、调度与审批',prior_over,overhead/n),('全程摊销含未闭合',prior_all,used['总计'][4]/n)]:
  ls.append(f'|{k}|{old:,.1f}|{new:,.1f}|{(new/old-1)*100:+.1f}%|')
 ls+=['',f'已完成轮次的八岗构造最大为每题 {max(float(i["构造均摊"]) for i in rows):,.1f}。工作量按两题共享输入均摊。会话分项见用量.csv，周额度只引用平台观测值。与上轮样本量不同，主控和审批还受固定成本摊薄的影响。',
 '','优先按扩测样本评估，校准题与异常敏感性分列在实验报告。具体失分见扩测诊断和逐卷双评。原始复算可在目录下运行 node engine/rescore.js，不用联网。']
 (root/'成本与复核.md').write_text('\n'.join(ls)+'\n')
 print(status,n,len(ep),len(unpaired),'spent',current[1],'unclosed',partial,'per question',round(used['总计'][4]/n))
def pack():
 out=root.parent/(root.name+'_50题完整复核.zip')
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=5) as z:
  for p in sorted(root.rglob('*')):
   if not p.is_file() or p.is_symlink() or (p.suffix=='.pyc' and 'jobs' not in p.parts) or p.name.endswith('.tmp'):continue
   z.write(p,p.relative_to(root.parent))
 with zipfile.ZipFile(out) as z:assert z.testzip() is None;print('archive',len(z.namelist()),out.stat().st_size)
if __name__=='__main__':
 import sys
 done()
 if '--pack' in sys.argv:pack()
