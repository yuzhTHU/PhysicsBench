"""Separate first-read costs by prompt, later inputs and output. No network or model."""
from pathlib import Path
import csv,sys,json,collections,statistics,re,hashlib
from compare import get,read,emit
root=Path(__file__).resolve().parent
def detail(path):
    rows=read(path/'records/响应.csv')
    ids=collections.defaultdict(list)
    for r in rows:
        if r['阶段'] in ('首评','作答','参考','选文','改题','量表','每轮主控'):
            ids[r['轮次'],r['角色']].append(r)
    ret=[]
    for (name,k),items in ids.items():
        first=items[0]
        role=k[:6] if k.startswith('Solve') else first['阶段']
        i=sum(int(v['未缓存输入']) for v in items)
        o=sum(int(v['输出'])for v in items)
        reasoning=sum(int(v['输出中推理'])for v in items)
        ret.append(dict(批次=path.name,轮次=name,岗位=k,类型=role,响应数=len(items),首轮未缓存输入=int(first['未缓存输入']),
            首轮缓存输入=int(first['缓存输入']),后续未缓存输入=i-int(first['未缓存输入']),输出=o,其中推理=reasoning,净消耗=i+o))
    return ret
def main():
    old=root.parent/'直接交卷_6题'
    jobs=detail(old)+detail(root)
    emit(root/'会话用量对照.csv',jobs)
    trends=[]
    for label in ('每轮主控','选文','改题','参考','量表','Solve0','Solve1','Solve2','Solve3','首评'):
        for batch in [old,root]:
            selected=[x for x in jobs if x['批次']==batch.name and x['类型']==label]
            keys=['首轮未缓存输入','后续未缓存输入','输出','其中推理','净消耗']
            total=[sum(x[k]for x in selected)/6 for k in keys]
            trends.append(dict(类型=label,批次=batch.name,会话数=len(selected),**dict(zip(keys,total))))
            print(label,batch.name,*[round(x)for x in total])
    emit(root/'岗位每题均值.csv',trends)
    ev=[]
    for row in read(root/'逐题结果.csv'):
        name,t=row['题号'].split('/')
        w=root/name;p=w/t
        first=get(p/'first.json')
        assert first==get(p/'results.json') and len(first['jobs'])==1 and 'second' not in first['codes']
        mapping={v['blind']:v['m']for v in get(p/'anon.json').values() if v['g']==1}
        key=first['jobs'][0];d=w/'inbox'/key;j=w/'jobs'/key
        prompt=get(j/'job.json')['cmd'][-1]
        assert prompt.count((p/'frozen/reference.md').read_text().strip())==1
        review=(j/'reply.md').read_text().strip().splitlines()
        assert len(review)==4-len(first['skipped'])
        for pos,line in enumerate(review,1):
            blind,code,evidence=line.split(maxsplit=2)
            i=mapping[blind]
            body=(w/'jobs'/f'Solve{i}{t}'/'output/answer.txt').read_text()
            assert body==(d/(blind+'.txt')).read_text() and prompt.count(body)==1
            assert code==first['codes']['first'][i]
            assert not any(k in evidence for k in mapping if k!=blind)
            ev.append(dict(题号=row['题号'],顺序=pos,匿名号=blind,模型=['Luna','Sol','6 Astra','6.3 Astra'][i],
                原文字数=len(body),附件文件数=sum(x.is_file()for x in (d/blind).rglob('*')),十项=' '.join(code),分数=first['all']['Y'][i],
                证据=evidence,答卷摘要=hashlib.sha256(body.encode()).hexdigest()))
    emit(root/'首评证据核对.csv',ev)
    for i in (1,2,3,4):
        group=[x for x in ev if x['顺序']==i]
        print(i,collections.Counter(x['模型']for x in group))
if __name__=='__main__':main()
