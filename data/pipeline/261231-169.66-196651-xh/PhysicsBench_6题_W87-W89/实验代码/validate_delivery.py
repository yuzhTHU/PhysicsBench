"""Rebuild submission provenance and token comparison from local experiment records only."""
import csv,json,sys,hashlib,collections,statistics
from pathlib import Path
from compare import get,read,emit
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'engine'))
from direct import verify_receipt
from settings import check_cmd
models=['Luna','Sol','6 Astra','6.3 Astra']
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def gather(path,direct):
    tokens=read(path/'records/响应.csv')
    rows=collections.defaultdict(list)
    cost=collections.Counter()
    for r in tokens:
        if r['阶段']=='作答':
            rows[r['轮次'],r['角色']].append(r)
    assert len(rows)==24
    urls=read(path/'写卷后输入.csv')
    submitted={(r['题号'],r['模型']):r for r in urls}
    ret=[]
    protocol=get(path/'records/protocol.json')
    assert protocol['effort']=='medium' and protocol['mode']=='explore'
    assert protocol['items']==6 and protocol['formal']=='full'
    for n in protocol['rounds']:
        w=path/f'W{n}'
        for t in 'AB':
            p=w/t
            review=get(p/'results.json')
            assert review==get(p/'first.json') and 'second' not in review['codes']
            for i,model in enumerate(models):
                k=f'Solve{i}{t}';j=w/'jobs'/k
                m=get(j/'job.json');cmd=m['cmd']
                check_cmd(cmd)
                assert cmd[-1]==(p/'frozen/solver.txt').read_text()
                assert cmd[:-2]==get(path/f"W{protocol['rounds'][0]}"/'jobs'/f'Solve{i}A'/'job.json')['cmd'][:-2]
                if direct:
                    ref=get(path.parent/'直接交卷_6题'/'W84'/'jobs'/f'Solve{i}A'/'job.json')
                    assert cmd[:-2]==ref['cmd'][:-2],k
                    d=verify_receipt(j,m)
                else:d={'mode':'file'}
                a=j/'output/answer.txt'
                data=rows[w.name,k];id_=w.name+'/'+t
                old=submitted[id_,model]
                net=sum(int(r['未缓存加输出']) for r in data)
                assert net==int(old['作答token'])
                text=a.read_text() if a.is_file() else ''
                ret.append(dict(批次=path.name,题号=id_,模型=model,交卷=d['mode'],正文字符=len(text),
                    预存字节=d.get('prefix_bytes',len(text.encode())),交卷字节=len(text.encode()),
                    SHA256=digest(a) if a.is_file() else '',首评分=review['all']['Y'][i],
                    写卷请求=int(old['写卷请求数']),写后输入=int(old['写后输入']),响应数=len(data),
                    首次缓存=int(data[0]['缓存输入']),首次未缓存=int(data[0]['未缓存输入']),
                    未缓存输入=sum(int(r['未缓存输入'])for r in data),输出=sum(int(r['输出'])for r in data),
                    其中推理=sum(int(r['输出中推理'])for r in data),消耗=net,耗时秒=round(m['end']-m['start'],2)))
    return ret

def main():
    prev=root.parent/'直接交卷_6题'
    for file in ['review/grade.js','review/single.py','engine/physics.py','engine/exam.py','engine/settings.py',
        'engine/difficulty_screen.py','design/position.py','design/fourier.py','engine/base/frozen/rule.md',
        'engine/base/frozen/exam.txt','engine/base/frozen/rater.txt','engine/base/frozen/single.txt','engine/base/frozen/grading.js']:
        assert digest(prev/file)==digest(root/file),file
    rows=gather(prev,True)+gather(root,True)
    emit(root/'交卷逐卷对照.csv',rows)
    summary=[]
    for model in models+['四模型合计']:
        for path in (prev,root):
            a=[r for r in rows if r['批次']==path.name and (model==r['模型'] or model=='四模型合计')]
            info=dict(批次=path.name,模型=model,直接交卷=sum(r['交卷']=='direct' for r in a),分段交卷=sum(r['交卷']=='split' for r in a),
                    完整落盘=sum(r['交卷']=='file'for r in a),平均分=statistics.mean(r['首评分']for r in a))
            for key in '正文字符 响应数 写卷请求 写后输入 首次未缓存 未缓存输入 输出 其中推理 消耗'.split():
                info[key]=sum(r[key]for r in a)/6
            summary.append(info)
            print(model,path.name,*[round(info[k])for k in '直接交卷 分段交卷 完整落盘 正文字符 写后输入 未缓存输入 输出 其中推理 消耗'.split()])
    emit(root/'交卷分模型对照.csv',summary)
if __name__=='__main__':main()
