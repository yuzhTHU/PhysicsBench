"""只基于本批既有数据生成解释，禁止用统计结果回调评审。"""
from statistics import mean
from collections import Counter
from pgc import need

def render(result, rows, blocks, usage):
    def show(x):
        return '不可估' if x is None else f'{x:.2f}'
    def delta(r):
        return None if r['score'] is None else r['score']-mean(mean(p['points']) for p in r['reviews'])
    raw,final=result['原始'],result['终审']
    keys=sorted(raw['逐题'])
    need(len(blocks)==len(keys)==6 and len(rows)==24 and len(usage)==result['回执数'],'复盘缺项')
    changed=[delta(r) for r in rows if r['score'] is not None]
    complete=[r for r in rows if r['status']=='完整再发现']
    changed100=[r for r in rows if r['score'] is not None and all(mean(p['points'])==100 for p in r['reviews']) and r['status']!='完整再发现']
    out=['# 六题自动复盘','',
        ('**达标。**' if result['达标'] else '**本批未达标。**')+f" 原始双评平均 EDI {show(raw['平均EDI'])}，自动终审 {show(final['平均EDI'])}，最高每题 {result['用量']['最高']:,} token。人工待办 {result['人工待办']}。",
        '','[分数与分项用量](逐题结果.csv) · [原始账本](消耗明细.csv) · [逐项物理证据](批次/结果/evaluation.json)','',
        '|题目|双评 EDI|终审 EDI|终审分数，能力由低至高|去缓存用量|消耗最大环节|判断|',
        '|---|---:|---:|---|---:|---|---|']
    names=['制题和审核','作答','双评','终审和抽检','格式修正']
    errors=Counter()
    for x in blocks:
        k=x[0]
        a=raw['逐题'][k]['EDI']
        b=final['逐题'][k]['EDI']
        v=final['逐题'][k]['终分']
        labels=[]
        if k in result['无效题']:labels+=['无效']
        if x[-2]>=200000:labels+=['超预算']
        if a is None or b is None:labels+=['拟合不可估']
        if any(n is not None and not min(raw['ECI'])<=n<=max(raw['ECI']) for n in [a,b]):labels+=['锚点外推']
        if None not in v and any(q>p for q,p in zip(v,v[1:])):labels+=['分数非单调']
        errors.update(labels)
        need(sum(x[11:16])==x[-2],'逐题复盘账本不一致')
        out+=[f"|[{k}](批次/公开/{k}/question.md)|{show(a)}|{show(b)}|{' / '.join(map(show,v))}|{x[-2]:,}|{names[x[11:16].index(max(x[11:16]))]}|{'、'.join(labels) or '无预警'}|"]
    out+=['','## 评分变化','',
          f"有效终分 {len(changed)}/24。相对两票均分，上调 {sum(v>1e-6 for v in changed)} 份，下调 {sum(v< -1e-6 for v in changed)} 份。完整再发现 {len(complete)} 份。双评均满分但终审未确认完整的有 {len(changed100)} 份。分歧和改判不能当作错误率。",'']
    for r in sorted(rows,key=lambda r:(r['id'],r['participant'])):
        d=delta(r)
        if d is None or abs(d)>1e-6 or r in complete or r in changed100:
            k,m=r['id'],r['participant']
            f=r.get('third_form',r['forms'][0])
            note=(f['reason']+' '+f['impact']).strip()
            note=note.replace('&','&amp;').replace('<','&lt;').replace('>','&gt;').replace('[','［').replace(']','］').replace('\n',' ')
            out+=[f"- [{k} {m}](批次/答卷/{m}/{k}.md) {r['status']}，终分 {show(r['score'])}。{note}"]
    totals=[sum(x[j] for x in blocks) for j in range(11,16)]
    need(sum(totals)==sum(v[-2] for v in usage),'复盘合计不一致')
    out+=['','## 开销与不确定性','','，'.join(f'{n} {t:,}' for n,t in zip(names,totals))+f'，共 {sum(totals):,} token。已计入本批所有制题返修和评阅回执。','']
    if errors['超预算']:
        out+=[f"有 {errors['超预算']} 题超过或达到每题上限。题均不能替代逐题核算。以下列出超预算各题的最大单次调用。",'']
        for x in blocks:
            if x[-2]>=200000:
                cost=max([u for u in usage if u[0]==x[0]],key=lambda u:u[-2])
                out+=[f"- {x[0]} 的 {cost[2]} 使用 {cost[-2]:,} token。"]
        out+=['']
    if errors['拟合不可估']:out+=['拟合不可估时保留原题和四档分数，不用其余题目的均值替代。','']
    if errors['锚点外推'] or errors['分数非单调']:out+=['四个锚点对梯度的约束有限。外推值及非单调分数需要结合上表原始表现解读。','']
    if final['平均EDI'] is not None:
        values=[v['EDI'] for v in final['逐题'].values()]
        lo,hi=min(values),max(values)
        out+=[f'仅作敏感性检查，每次留出一题，自动终审其余五题的均值在 {(sum(values)-hi)/5:.2f} 至 {(sum(values)-lo)/5:.2f} 之间。达标判断始终使用六题。','']
    out+=['同源模型有共同偏差。评分高表示满足本题证据标准，不保证达到期刊录用要求。不得据当批得分调整判分或删题。','']
    return '\n'.join(out)
