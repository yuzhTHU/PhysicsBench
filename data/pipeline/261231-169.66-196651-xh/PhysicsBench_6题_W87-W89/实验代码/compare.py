"""Compare the exploration portion only. No model calls. Excludes the outside research chat."""
from pathlib import Path
import csv,json,statistics,collections,sys
import math
def read(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def emit(p,rows):
    with p.open('w',encoding='utf-8-sig',newline='')as f:
        out=csv.DictWriter(f,fieldnames=list(rows[0]));out.writeheader();out.writerows(rows)
def get(p):return json.loads(p.read_text())
def parts(path):
    rows=read(path/'records/响应.csv')
    assert len(rows)==len({r['response_id'] for r in rows})
    entries=read(path/'逐题结果.csv')
    n=len(entries)
    assert get(path/'records/protocol.json')['items']==n
    build=['选文','改题','参考','量表']
    charges=['外层调度','自动审批','辅助开发']
    totals=collections.Counter()
    for r in rows:
        stage=r['阶段']
        if stage=='复评':continue
        u,v=int(r['未缓存输入']),int(r['输出'])
        assert u+v==int(r['未缓存加输出'])
        for label in [stage,'全程']+(['构造'] if stage in build else [])+(['调度和审批'] if stage in charges else []):
            totals[label]+=u+v
            totals[label+'输入']+=u
            totals[label+'输出']+=v
            totals[label+'推理']+=int(r['输出中推理'])
            totals[label+'缓存']+=int(r['缓存输入'])
    amounts=[]
    for entry in entries:
        key=entry['题号']
        w,t=key.split('/')
        p=path/w/t
        first=get(p/'first.json')
        assert first['all']['valid']
        y=first['all']['Y'];d=first['all']['d']
        assert math.isclose(d,float(entry['首评EDI']))
        shared=totals['调度和审批']/n
        base=float(entry['探索岗位合计'])
        body=float(entry['构造'])+float(entry['主控'])+float(entry['作答'])+float(entry['首评'])
        assert body==base
        tests=get(p.parent/'删项改后.json')['result'][t]['tests']
        q=(p/'public/question.txt').read_text()
        chunks=[]
        for ev in map(json.loads,(p.parent/f'jobs/Solve3{t}/events.jsonl').open()):
            x=ev.get('item',{})
            if ev['type']=='item.completed' and x.get('type')=='command_execution' and 'question.txt' in x['command']:
                s=x['aggregated_output'].strip()
                if s and s in q:chunks.append(s)
        repeat=sum(map(len,chunks))-sum(map(len,set(chunks)))
        amounts.append(dict(题号=key,首评EDI=d,超170=d>170,联合达标=first['all']['joint'],Luna=y[0],Sol=y[1],Astra=y[2],强档=y[3],
            构造=float(entry['构造']),主控=float(entry['主控']),作答=int(entry['作答']),首评=int(entry['首评']),调度审批均摊=shared,
            全程=base+shared,低于20万=base+shared<200000,异常=entry['异常'],强档题面读取=len(chunks),强档重复读取字符=repeat,
            删去三远孔单填超差=tests['drop_far_single']['count'],删去额外孔对单填超差=tests['drop_pulse_single']['count'],仅保留单项干涉超差=tests['witness_only']['count']))
    assert math.isclose(sum(r['全程']for r in amounts),totals['全程'])
    print(path.name,'n',n,'全程',totals['全程'],'均值',round(totals['全程']/n),'EDI',round(statistics.mean(a['首评EDI']for a in amounts),5),'达标',sum(a['低于20万'] for a in amounts),'重复字符',round(statistics.mean(a['强档重复读取字符']for a in amounts)))
    return totals,amounts
def main(root):
    old,o=parts(root.parent/'直接交卷_6题')
    new,a=parts(root)
    assert len(o)==len(a)==6
    rows=[]
    for label in ['选文','改题','参考','量表','构造','作答','首评','每轮主控','调度和审批','全程']:
        for field in ['','输入','输出','推理','缓存']:
            k=label+field
            rows.append(dict(阶段=label,口径=field or '未缓存加输出',前批总量=old[k],本批总量=new[k],前批均值=old[k]/len(o),本批均值=new[k]/len(a),平均节省=(old[k]-new[k])/6,降幅=1-new[k]/old[k] if old[k] else None))
        print(label,old[label],new[label],round((old[label]-new[label])/6))
    emit(root/'探索成本对照.csv',rows)
    emit(root/'全程逐题.csv',a)
    assert not any(r['阶段']=='复评' for r in read(root/'records/响应.csv'))
    cap=200000*len(a)
    print('扣除首评仍需节省',new['全程']-new['首评']-cap,'现有首评不变时四模型平均预算空间',(cap-new['全程']+new['作答'])/len(a))
    for r in a:print(r['题号'],round(r['全程']),round(r['首评EDI'],2),r['强档'],r['强档重复读取字符'],r['异常'])
if __name__=='__main__':main(Path(__file__).resolve().parent)
