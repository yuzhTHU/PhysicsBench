"""Measure the balanced position exposure, signal sensitivity, solver formatting and latency. Offline only."""
import collections,json,re,statistics,sys
from pathlib import Path
from compare import get,read,emit
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'engine'))
from selection import passes,signal,options
def same(c):return sum(a==b for a,b in zip(c['py'],c['pz']))
def historical(folder):
    src=read(folder/'50题成绩.csv')
    records=[]
    def push(sample,q,c,grade,edi,flag):
        if c['branch']!=2 or c['old'][16]!=5:return
        records.append(dict(批次=sample,题号=q,相同映射=same(c),共同映射=bool(same(c)),反射=c['legs'],中孔随动=c['old'][17],
                            结构=c['geom'],强档分=float(grade),EDI=float(edi),异常=flag))
    for r in src:
        w,t=r['题号'].split('/')
        push('原50题',r['题号'],get(folder/'实验记录'/w/'config.json')[t],r['6.3Astra'],r['EDI'],r['异常'])
    for name in ['全程medium_6题','精简评卷_6题','直接交卷_6题','相干虚部_6题']:
        path=folder/name
        if not (path/'逐题结果.csv').is_file():continue
        for r in read(path/'逐题结果.csv'):
            w,t=r['题号'].split('/')
            push(name,r['题号'],get(path/w/'config.json')[t],get(path/w/t/'first.json')['all']['Y'][3],r['首评EDI'],r['异常'])
    return records
def split_report(records,cond):
    for value in (False,True):
        group=[r for r in records if cond(r) and r['共同映射']==value]
        if group:print(value,len(group),'6.3',round(statistics.mean(r['强档分']for r in group),3),'EDI',round(statistics.mean(r['EDI']for r in group),3),'full',sum(r['强档分']==100 for r in group))
def main():
    hist=historical(root.parent)
    emit(root/'五副本相干虚部历史对照.csv',hist)
    for criterion in [lambda r:r['批次']=='原50题' and not r['异常'],lambda r:r['批次'] not in ('相干虚部_6题','原50题') and not r['异常'],lambda r:r['批次']=='相干虚部_6题']:
        split_report(hist,criterion)
    selected=[];body=[]
    for p in [root.parent/'直接交卷_6题',root]:
        for r in read(p/'全程逐题.csv'):
            n,t=r['题号'].split('/');w=p/n;c=get(w/'config.json')[t]
            if p==root:
                idx=options(w).index(get(w/'config.json'))
                test=get(w/'删项改后.json')['result'][t]
                checked=signal(test['tests'])
                assert passes(checked)
                assert get(w/'删项选文.json')['result'][t]==test
                assert c['branch']==2 and c['old'][16:18]==[5,1] and c['legs']=='z'
                for job in ('Source1','Source2','Problem2'):
                    part=get(w/f'partial-{job}.json')['rows'][t]
                    assert set(part['codes'])==set('GMHBRDSA')
                selected.append(dict(题号=n+'/'+t,物理候选序号=idx,结构=c['geom'],右置换=str(c['py']),左置换=str(c['pz']),
                     共同映射数=same(c),扇区切换=str(c['old'][18:]),权重=c['bias'],删三远孔单填超差=checked['count'][0],
                     删新增孔对单填超差=checked['count'][1],局部干涉核验仍超差=checked['count'][2],删三远孔单填后合格角数=checked['angle_pass'],
                     距离与增益超差数=str(checked['transfer']),强档分=r['强档'],EDI=r['首评EDI'],全程token=r['全程']))
            for i,model in enumerate(['Luna','Sol','6 Astra','6.3 Astra']):
                j=w/'jobs'/f'Solve{i}{t}'
                answer=j/'output/answer.txt'
                text=answer.read_text() if answer.exists() else ''
                body.append(dict(批次=p.name,题号=n+'/'+t,模型=model,字符=len(text),字节=len(text.encode()),
                     TeX命令数=len(re.findall(r'\\[A-Za-z]+',text)),行数=len(text.splitlines()),
                     Markdown表格行=sum(line.lstrip().startswith('|')for line in text.splitlines()),
                     卷内附件=sum(v.is_file() and v.name!='answer.txt' and '__pycache__' not in v.parts for v in (j/'output').rglob('*'))))
    assert len(selected)==6 and len(body)==48
    emit(root/'选题与删项核对.csv',selected);emit(root/'排版对照.csv',body)
    for b in ['直接交卷_6题','相干虚部_6题']:
        for m in [None,'6.3 Astra']:
            sub=[r for r in body if b==r['批次'] and (m is None or m==r['模型'])]
            print(b,m,[round(sum(i[k]for i in sub)/6,1)for k in ['字符','字节','TeX命令数','Markdown表格行']])
    jobs=read(root/'会话用量对照.csv');delta=[]
    for k in ['每轮主控','选文','改题','参考','量表','作答','首评','全部岗位']:
        a=[[j for j in jobs if j['批次']==p and (k=='全部岗位' or j['类型']==k or (k=='作答' and j['类型'].startswith('Solve')))] for p in ['直接交卷_6题',root.name]]
        x,y=[sum(int(i['首轮缓存输入'])for i in s)for s in a]
        u,v=[sum(int(i['首轮未缓存输入'])+int(i['首轮缓存输入'])for i in s)for s in a]
        delta.append(dict(岗位=k,上批首次缓存=x,本批首次缓存=y,本批少命中=x-y,上批首次总输入=u,本批首次总输入=v,首次总输入变化=v-u))
    emit(root/'首次请求缓存对照.csv',delta)
if __name__=='__main__':main()
