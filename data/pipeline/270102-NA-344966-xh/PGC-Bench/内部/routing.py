"""冻结双评之后的自动计分、匿名争议裁决与稳定抽检。"""
from collections import defaultdict
from statistics import mean
import json
import pgc
from pgc import need,sha

def check_form(f,report):
    if f['revision']=='claim':
        need(f.get('affected') and {c['id'] for c in f.get('errors',[])}==set(f['affected']),'须定位每个错误')
    for c in f['claims']:
        v=c['verdict']
        full=min(c[a] for a in pgc.AXES)==4
        need(full==(v=='met'),'分档与判据不一致 '+c['id'])
    if f.get('fatal'):need(f['revision']=='claim' and f['editorial']!='ready','致命错误须定位且不可直接整理')
    need(f['editorial']!='ready' or f['revision']!='claim','须更正主要结论不能仅整理')
    for c in f.get('errors',[]):
        need(len(report.splitlines()[c['line']-1].strip())>=4,'缺少有效错误行')

def plan(row):
    a,b=row['reviews']
    flags=[]
    for t in (a,b):
        if t['route'] in ('input_gap','reference_issue') or 'blocked' in t['tests']:flags.append('题源或输入')
        if t['route']=='alternative' or 'different' in t['tests']:flags.append('独立发现')
        if t['fatal'] or t['revision']=='claim':flags.append('结论性错误')
        if min(t['points'])==100:flags.append('完整候选')
    if a['points']!=b['points'] or a['tests']!=b['tests']:flags.append('逐项证据')
    if any(abs(i-j)>=2 for x,y in zip(a['levels'],b['levels']) for i,j in zip(x,y)):flags.append('证据范围')
    if a['editorial']!=b['editorial']:flags.append('报告自身质量')
    return sorted(set(flags))

def schedule(rows):
    groups=defaultdict(list)
    for r in rows:groups[(r['id'],r['report'])].append(r)
    pool=defaultdict(list)
    for (k,h),rs in groups.items():
        for r in rs:
            r['legacy_issues']=r['issues'][:]
            r['why']=plan(r)
            if len(rs)>1:r['why'].append('同卷一致性')
            r['stage']='仲裁' if r['why'] else '双评'
            if not r['why']:pool[k].append(r)
    for k,rs in pool.items():
        r=min(rs,key=lambda v:sha(('pgc-sample-v1/'+k+'/'+v['report']).encode()))
        r.update(stage='抽检',why=['同分部分卷按固定摘要顺序抽一份'])

def challenges(r):
    # 不带票数、原分数、作者、评审身份或预定结论。每条更正均带原始行号。
    issues=set()
    for f in r['forms']:
        for x in f.get('errors',[]):
            issues.add(x['id']+' L'+str(x['line'])+' '+x['why'])
        if f.get('also_affected'):
            issues.add('连带影响 '+','.join(f['also_affected'])+' '+f['impact'])
        if f['route']!='aligned' or f['fatal']:
            issues.add('范围 '+f['reason']+' '+f['impact'])
    for a,b in zip(*(f['claims'] for f in r['forms'])):
        if a['verdict']!=b['verdict'] or min(a[t] for t in pgc.AXES)!=min(b[t] for t in pgc.AXES):
            for c in (a,b):issues.add(c['id']+' '+c['why_v'])
    return sorted(issues)

def bind(r):
    return sha(pgc.encode(dict(notes=challenges(r),forms=r['forms'])))

def finish(r,third=None):
    a,b=r['reviews']
    if r['stage']=='双评':
        need(not plan(r) and third is None,'双评不能跳过争议')
        r.update(issues=[],final_points=a['points'],score=mean(a['points']),status='部分成立' if max(a['points']) else '未建立',editorial=a['editorial'],uncertainty=[])
        return
    need(third is not None,'缺少独立仲裁')
    t,f=third
    notes=challenges(r)
    need(f.get('context_sha256')==bind(r),'仲裁意见与原评不符')
    replies=f.get('responses')
    need(isinstance(replies,list) and len(replies)==len(notes) and all(isinstance(v,str) and len(v.strip())>=4 for v in replies),'必须逐条核对异议')
    invalid=t['route'] in ('reference_issue','input_gap') or 'blocked' in t['tests']
    alt=t['route']=='alternative' or 'different' in t['tests']
    if alt:need(f['extra'].strip() not in ('无','无。','none'),'不同发现须说明证据及范围')
    risk=[]
    if any(v['points']!=t['points'] for v in (a,b)):risk.append('分档差异')
    if any(v['revision']!=t['revision'] for v in (a,b)):risk.append('更正分歧')
    if any(v['fatal']!=t['fatal'] for v in (a,b)):risk.append('致命性分歧')
    if any(v['route']!=t['route'] for v in (a,b)):risk.append('研究范围分歧')
    if any(x!=y and x!=z for x,y,z in zip(t['points'],a['points'],b['points'])):risk.append('仲裁出现新档位')
    status=('题目无效' if invalid else ('支持子任务' if t['scope']=='子任务' else '完整再发现') if t['candidate']
            else '另有独立发现' if alt else '原文覆盖完整但报告需修改' if min(t['points'])==100
            else '部分成立' if max(t['points']) else '未建立')
    r.update(issues=[],third=t,third_form=f,objections=notes,final_points=t['points'],score=None if invalid else mean(t['points']),
             status=status,editorial=t['editorial'],uncertainty=risk)

def reconcile(rows):
    groups=defaultdict(list)
    for r in rows:groups[r['id'],r['report']].append(r)
    for group in groups.values():
        if len(group)==1:continue
        # 同题同文只采用一份预定裁决，按卷号选取，与模型和得分无关。任一致命题源问题仍整题作废。
        ref=min(group,key=lambda r:r['forms'][0]['binding']['ticket'])
        for r in group:
            for name in ('status','editorial','score','final_points'):r[name]=ref[name]
            r['same_as']=ref['forms'][0]['binding']['ticket']
    invalid={r['id'] for r in rows if r['status']=='题目无效' or r.get('third',{}).get('route') in ('input_gap','reference_issue') or 'blocked' in r.get('third',{}).get('tests',[])}
    for r in rows:
        if r['id'] in invalid:r.update(score=None,status='题目无效')
    return invalid
