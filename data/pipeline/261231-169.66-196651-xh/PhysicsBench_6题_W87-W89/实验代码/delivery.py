"""Measure inputs immediately after answer file writes. Does not replay a model."""
from pathlib import Path
import re,json,collections
from compare import read,emit
root=Path(__file__).resolve().parent

def matches(x):
    if x['type']=='command_execution':
        return bool(re.search(r'>{1,2}\s*[.\/]*answer\.txt\b',x['command']))
    return x['type']=='file_change' and any(Path(y['path']).name=='answer.txt' for y in x['changes'])

def measure(w,job,rows):
    # A complete one-tool-response trace maps each tool to exactly one usage row.
    events=list(map(json.loads,(w/'jobs'/job/'events.jsonl').open()))
    assert events[-1]['type']=='turn.completed'
    seq=[];pending=[]
    for x in events:
        if x['type']!='item.completed':continue
        a=x['item']
        if a['type'] in ('command_execution','file_change'):pending.append(a)
        if a['type']=='tool_call':
            seq.append(pending);pending=[]
    assert not pending and len(seq)+1==len(rows),(w.name,job,len(seq),len(rows))
    flags=[any(map(matches,v))for v in seq]
    # Ignore writes followed by more calculation. Only uninterrupted final runs count here.
    last=len(flags)
    while last and flags[last-1]:last-=1
    costs=[]
    for i,flag in enumerate(flags):
        if not flag:continue
        output=int(rows[i]['输出'])
        after=int(rows[i+1]['未缓存输入'])
        costs.append((i,after,min(after,output),i>=last))
    return dict(题号=w.name+'/'+job[-1],模型=['Luna','Sol','6 Astra','6.3 Astra'][int(job[-2])],
                作答token=sum(int(r['未缓存加输出']) for r in rows),写卷请求数=len(costs),
                写后输入=sum(y for _,y,_,_ in costs),按前次输出截断=sum(z for _,_,z,_ in costs),
                末尾连续写卷请求数=len(flags)-last,末尾写后输入=sum(y for _,y,_,k in costs if k),
                末尾按前次输出截断=sum(z for _,_,z,k in costs if k),
                末尾回执输入=costs[-1][1] if costs and costs[-1][3] else 0)

def main(root):
    log=collections.defaultdict(list)
    for r in read(root/'records/响应.csv'):
        if r['阶段']=='作答':log[r['轮次'],r['角色']].append(r)
    out=[measure(root/w,k,log[w,k])for w,k in sorted(log)]
    assert len(out)==24
    emit(root/'写卷后输入.csv',out)
    for model in ['Luna','Sol','6 Astra','6.3 Astra','全部']:
        print(model,{key:round(sum(v[key] for v in out if model=='全部' or v['模型']==model)/6,1) for key in list(out[0])[3:]})
if __name__=='__main__':main(root)
