#!/usr/bin/env python3
"""四档试测难度诊断。只读取已核对的双评，永不修改回执、裁决和评分。"""
import argparse, math, json, tempfile, sys, csv, re
from statistics import mean
from pathlib import Path
sys.dont_write_bytecode=True
ECI=(157,164,169,175)
def fit(y):
    if len(y)!=4 or not all(type(p) in (int,float) and 0<=p<=100 for p in y):raise ValueError('须为四档合法分数')
    if len(set(y))==1:return None
    if sum(0<v<100 for v in y)<=1 and list(y) in (sorted(y),sorted(y,reverse=True)):return None
    z=[x-166 for x in ECI]
    m=mean(y)/100
    a,b=0.,math.log(m/(1-m))
    for _ in range(80):
        s=t=u=h=k=0.
        for x,q in zip(z,y):
            p=1/(1+math.exp(min(700,-a*x-b)))
            w=p*(1-p)
            s+=w;t+=w*x;u+=w*x*x;h+=q/100-p;k+=x*(q/100-p)
        det=s*u-t*t
        if det<1e-12 or a>3:return None
        a+=(k*s-h*t)/det
        b+=(h*u-k*t)/det
        if abs(h)+abs(k)<1e-9:break
    else:return None
    if a<=0:return None
    d=166-b/a
    return d if math.isfinite(d) else None

def metrics(rows,order):
    if len(order)!=4 or len(set(order))!=4:raise ValueError('必须明确给定四个互异的能力锚点')
    idx={(r['id'],r['participant']):r for r in rows if r['participant'] in order}
    keys=sorted(set(r['id'] for r in rows))
    if len(keys)!=6 or len(idx)!=24 or len(idx)!=sum(r['participant'] in order for r in rows):raise ValueError('仅适用于同一批次的六题四档，各一次有效作答')
    result={}
    ys=[]
    for key in keys:
        pair=[idx[key,m]['reviews'] for m in order]
        if any(len(p)!=2 for p in pair):raise ValueError('未齐匿名双评')
        y=[mean(mean(j['points']) for j in p) for p in pair]
        ys.append(y)
        result[key]=dict(诊断分=y,EDI=fit(y),单评敏感性=[fit([mean(p[i]['points']) for p in pair]) for i in (0,1)])
    each=[i['EDI'] for i in result.values()]
    avg=mean(each) if None not in each else None
    group=list(map(mean,zip(*ys)))
    return dict(四档=order,ECI=ECI,逐题=result,平均EDI=avg,四档均分=group,均分拟合EDI=fit(group),状态='含不可估计题，禁止删题报达标' if avg is None else '仅为双评原始诊断，另见自动裁决后成绩')

def diagnostics(rows,stats):
    """预警只影响解释和题目复盘，不能用于删题、加分或改写裁决。"""
    each=stats['逐题']
    all_edi=[v['EDI'] for v in each.values()]
    alerts={}
    for k,v in each.items():
        sample=[r for r in rows if r['id']==k]
        y=v['诊断分']
        ready_partial=[r for r in sample if all(x['editorial']=='ready' and not x['candidate'] for x in r['reviews'])]
        extrap=v['EDI'] is not None and not ECI[0]<=v['EDI']<=ECI[-1]
        omitted=[a['EDI'] for j,a in each.items() if j!=k]
        alerts[k]=dict(超出能力锚点范围=extrap,四档都低于五十分=max(y)<50,
                     双评可整理但未双评完整=len(ready_partial),
                     其中两票均不超过三十五分=sum(all(x['raw']<=35 for x in r['reviews']) for r in ready_partial),
                     仅诊断留出本题其余均值=mean(omitted) if None not in all_edi else None)
    return alerts

def final_stats(rows,order):
    idx={(r['id'],r['participant']):r for r in rows}
    keys=sorted({r['id'] for r in rows})
    if len(idx)!=len(rows) or len(keys)!=6 or len(set(order))!=4 or len(rows)!=24:raise ValueError('需六题四档')
    by={}
    for k in keys:
        y=[idx[k,m]['score'] for m in order]
        by[k]=dict(终分=y,EDI=fit(y) if None not in y else None)
    vals=[v['EDI'] for v in by.values()]
    return dict(逐题=by,平均EDI=mean(vals) if None not in vals else None)

def budget(path,entries,order,third=()):
    """外部执行器的用量账。只校验账内一致性和对应关系。"""
    fixes={};required={};seen=set();amount={};receipts=set()
    for e in entries:
        k=e['id'];m=e['participant']
        if m not in order:continue
        required.setdefault(k,set()).update({'solve/'+m,'judge/'+e['tickets']['J1']['ticket'],'judge/J2'})
        fixes.setdefault(k,set()).add(e['tickets']['J2']['ticket'])
    for e in third:
        if e['participant'] in order:required[e['id']].add('third/'+e['arbiter']['ticket'])
    with path.open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            k=r['题号'];job=r['文件'];session=r['会话'].strip()
            if k not in required or not session or session in seen or (k,job) in receipts:raise ValueError('账本含批次外、空白或重复记录')
            seen.add(session);receipts.add((k,job))
            if job not in required[k] and not (re.fullmatch(r'fix/R[0-9a-f]{20}/[12]',job) and (job.split('/')[1] in fixes[k] or any(v.endswith('/'+job.split('/')[1]) for v in required[k]))) and not re.fullmatch(r'(blind|science|tech|retry|repair|author)[0-9]+',job):raise ValueError('账本任务与分卷不匹配 '+job)
            i,c,o=[int(r[t]) for t in ('输入','缓存','输出')]
            if min(i,c,o)<0 or c>i or i+o==0:raise ValueError('无效用量 '+job)
            if '未缓存加输出' in r and int(r['未缓存加输出'])!=i-c+o:raise ValueError('账本加总不一致 '+job)
            d=amount.setdefault(k,dict(未缓存加输出=0,全输入加输出=0))
            d['未缓存加输出']+=i-c+o;d['全输入加输出']+=i+o
    for k,jobs in required.items():
        have={s for key,s in receipts if key==k}
        if not jobs.issubset(have) or not all(any(n.startswith(x) for n in have) for x in ('blind','science','tech')):raise ValueError('用量账缺少试测环节 '+k)
    return dict(逐题=amount,题均=mean(r['未缓存加输出'] for r in amount.values()),最高=max(r['未缓存加输出'] for r in amount.values()),提示='按所列回执核算，另查未登记或中断请求。')

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('batch',type=Path)
    ap.add_argument('participants',nargs=4,help='按 ECI 157、164、169、175 顺序给出代号')
    ap.add_argument('--用量',type=Path,help='可选，按回执逐行登记的 UTF-8 CSV')
    args=ap.parse_args()
    import 测评 as flow
    root=args.batch.resolve()
    meta=flow.verify_jobs(root)
    with tempfile.TemporaryDirectory() as d:
        dest=Path(d)/'核对'
        flow.panel.join(root/'冻结',root/'分卷',root/'回执',dest)
        summary=flow.read(dest/'evaluation.json')
        if summary!=flow.read(root/'结果/evaluation.json'):raise ValueError('原始评阅与汇总不一致')
    result=metrics(summary['results'],args.participants)
    rows=[r for r in summary['results'] if r['participant'] in args.participants]
    result['终审']=final_stats(rows,args.participants)
    result['自动流程']=dict(卷数=len(rows),双评直接结算=sum(r['stage']=='双评' for r in rows),抽检=sum(r['stage']=='抽检' for r in rows),仲裁=sum(r['stage']=='仲裁' for r in rows),无效卷=sum(r['score'] is None for r in rows),人工待办=sum(bool(r['issues']) for r in rows))
    result['解释提醒']=diagnostics(rows,result)
    if args.用量:
        result['用量']=budget(args.用量,meta['entries'],args.participants,flow.third_jobs(root))
    print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
if __name__=='__main__':main()
