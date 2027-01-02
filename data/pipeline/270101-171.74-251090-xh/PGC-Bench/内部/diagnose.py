"""Summarize two independent opinions without fitting difficulty or changing a score."""
from collections import Counter
from statistics import mean
import pgc

def measure(rows):
    # Input contains only validated pairs, preserving editorial and analytic judgments.
    data=Counter()
    gap=[]
    for r in rows:
        data['n']+=1
        a,b=r['reviews']
        ready=[v['editorial']=='ready' for v in (a,b)]
        aligned=[v['route']=='aligned' and not v['fatal'] for v in (a,b)]
        evidence=[all(p==100 for p in v['points']) for v in (a,b)]
        data['ready']+=all(ready)
        data['conflict']+=any(x!=y or (x and s['fatal']) for x,y,s in zip(ready,evidence,(a,b)))
        data['disagree']+=a['editorial']!=b['editorial']
        data['candidate']+=all(v['candidate'] for v in (a,b))
        data['alternative']+=any(v['route']=='alternative' for v in (a,b))
        data['source']+=any(v['route'] in ('reference_issue','input_gap') for v in (a,b))
        data['fatal']+=any(v['fatal'] for v in (a,b))
        data['pending']+='third' in r
        gap.append(abs(a['raw']-b['raw']))
        for x,y in zip(a['levels'],b['levels']):
            data['pairs']+=1
            for axis,i,j in zip(pgc.AXES,x,y):
                data['same_'+axis]+=i==j
                data['gap_'+axis]+=abs(i-j)>=2
                data['full_'+axis]+=min(i,j)==4
                data['mention_'+axis]+=max(i,j)<=1
    data['mae']=round(mean(gap),2) if gap else None
    return data

def markdown(protocol,rows,totals):
    keys=protocol['ids']
    counts=Counter(r['id'] for r in rows)
    pgc.need(all(0<=counts[k]<=totals[k] for k in keys) and set(counts)<=set(keys),'诊断分母不符')
    n=sum(totals[k] for k in keys)
    s=measure(rows)
    notes=['# 评审诊断　仅协调人可见','',
      f"已有可核的独立双评 **{len(rows)}/{n}**。其余 {n-len(rows)} 份未形成有效配对，可能尚未派发或存在回执问题。下表只描述已有配对。未齐卷时不作跨模型或跨任务排名。",'',
      '两评都认为只需整理，说明他们认可报告限定的物理主张。是否重建了原论文的实质证据，需要另看各项发现。请特别检查二者不一致的报告，判断是原文要求过窄、公开材料不支持要求、另一种发现成立，还是证据确有缺口。','',
      '|题号|可核双评／计划|均选只需整理|严格完整候选|整体与分项冲突|整体意见不同|等效路线|参考或输入争议|自动终审|',
      '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for k in [*keys,None]:
        sub=measure([r for r in rows if r['id']==k]) if k else s
        values=[sub[v] for v in ['ready','candidate','conflict','disagree','alternative','source','pending']]
        notes.append(f"|{k or '总计'}|{sub['n']}/{totals[k] if k else n}|"+'|'.join(map(str,values) if sub['n'] else ['—']*7)+'|')
    notes+=['','严格完整候选须两评都认定各主发现三轴达 4、整体只需整理、限定整篇核心，各项竞争解释均有判别证据，无结论性错误或参考争议。完整候选一律追加独立终审。另有发现的价值和原文覆盖分分开报告。各列可重叠，不能求和作为仲裁总数。','',
            '## 应从哪一种证据入手','',
            '下表以一篇报告的一项发现为一个配对。三轴各自比较，不能把同一报告的多项发现当作相互独立的样本。','',
            '|轴|两评均达到论文强度|两评均只提及或缺失|完全同档|相差至少两档|',
            '|---|---:|---:|---:|---:|']
    for a,label in zip(pgc.AXES,('广度','深度','检验')):
        notes.append('|'+label+'|'+'|'.join(f"{s[col+a]}/{s['pairs']}" if s['pairs'] else '—' for col in ('full_','mention_','same_','gap_'))+'|')
    if rows:notes+=['',f"两评原始诊断分的平均绝对差为 {s['mae']:.2f} 分。该值只反映评分差异，不能检验物理正确性。"]
    notes+=['','## 自动终审','',
        '第三评阅会话收到匿名的科学异议，看不到前两票分数、投票身份和模型身份。终审重新评定每项并答复异议。完整候选应逐项有实质支撑。未触发的相同分项接受双评。意见差异保留在结果中，不等同错误率。','',
        '快照版本 `'+protocol['manifest']+'`。结果是自动评测，不能据此推断期刊是否录用。','']
    return '\n'.join(notes)
