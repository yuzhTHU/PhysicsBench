"""Build the six-item exports from the frozen archive. Run before sealing the SHA256 manifest."""
from 复核 import *
def emit(p,rows):
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
def get(p):return json.loads(p.read_text(encoding='utf8'))
def build():
    emit(stat/'题组拟合.csv',fits())
    modes=['omit_far_q1','omit_shift_reverse','exact','wrong_W_nu','reverse_B','extra_diff_free']
    reasons=['漏两远孔和三远孔单填，保留独立 ν 项','二阶差分漏平移因子 X，投影扇区反号','符合完整参考计算','双填分母取 1−dζ，保留次阶 ν 项','B 双捕获两列交换，ω 项变号','交换散射取 −1，折点核多乘 1−X']
    numbers=read(stat/'强档物理复算.csv')
    out=[];partial=[];jobs=[];prompts=code/'运行依据';prompts.mkdir(exist_ok=True)
    links=['# PhysicsBench · W87–W89 六题索引','','[公开题面](6题题面.zip) · [六题成绩](6题成绩.csv) · [逐卷评分证据](统计与复核/首评证据核对.csv) · [评分与物理复核](实验代码/README.md)','','每道题的两份参考推导、四份原始答卷与匿名评卷记录如下。括号内为百分制得分。','','| 题号 | 置换 | 题面 | 参考解与评分 | EDI |','|---|---|---|---|---:|']
    ans=['','## 四档答卷','','| 题号 | Luna | Sol | 6 Astra | 6.3 Astra | 评卷 |','|---|---|---|---|---|---|']
    with zipfile.ZipFile(root/'6题题面.zip','w',compression=zipfile.ZIP_DEFLATED)as z:
        for i,r in enumerate(read(stat/'全程逐题.csv')):
            name=r['题号'];w,t=name.split('/')
            d=exe/w/t;path='实验记录/'+name
            for fn in ['exam.txt','question.txt']:
                p=d/'public'/fn
                assert p.read_bytes()==(d/'frozen'/fn).read_bytes()
                z.write(p,p.relative_to(exe))
            title=(d/'public/question.txt').read_text().splitlines()[0].split('题',1)[-1].strip()
            e=get(d/'results.json')['all'];c=get(exe/w/'config.json')[t]
            trace=[a for a in numbers if a['题号']==name]
            hits=lambda m:sum(float(a[m+'_相对误差'])<=.005 for a in trace)
            assert len(trace)==14 and hits(modes[i])==14
            out.append(dict(题号=name,题目=title,置换阶数=c['order'],副本数=5,权重=c['bias'],Luna=e['Y'][0],Sol=e['Y'][1],**{'6Astra':e['Y'][2],'6.3Astra':e['Y'][3]},EDI=e['d'],Slope=e['a'],平均信息量=e['info'],末两档差值=e['gap'],超过170=e['high'],联合达标=e['joint'],交卷标记='Luna 零分短卷' if r['异常'] else '',流程token=r['全程'],强档符合参考值个数=hits('exact'),强档复算方式=reasons[i],重现卷面个数=hits(modes[i])))
            links.append(f"| {name} | {c['order']} 阶 | [{title}]({path}/public/question.txt) | [主解]({path}/frozen/reference.md) · [独立核验]({path}/frozen/details/second.md) · [量表]({path}/frozen/rubric.md) | {e['d']:.2f} |")
            row=[name]+[f'[{m}（{s:g}）](实验记录/{w}/jobs/Solve{j}{t}/output/answer.txt)' for j,(m,s) in enumerate(zip(['Luna','Sol','6 Astra','6.3 Astra'],e['Y']))]+[f'[匿名评语](实验记录/{w}/jobs/Rate1Batch{t}/reply.md)']
            ans.append('| '+' | '.join(row)+' |')
            for job in ['Source1','Source2','Problem2']:
                q=get(exe/w/f'partial-{job}.json')['rows'][t]
                partial.append(dict(题号=name,岗位=job,**q['points']))
    for j in sorted(exe.glob('W*/jobs/*/job.json')):
        cmd=get(j)['cmd'];w=j.parents[2].name;id=j.parent.name
        jobs.append(dict(轮次=w,岗位=id,模型=cmd[cmd.index('--model')+1],推理度=cmd[cmd.index('--effort')+1],原始记录=j.relative_to(root).as_posix(),实际提示词=cmd[-1]))
    assert len(jobs)==57
    emit(prompts/'岗位与提示词.csv',jobs)
    emit(stat/'部分解检查.csv',partial)
    emit(root/'6题成绩.csv',out)
    (root/'题目索引.md').write_text('\n'.join(links+ans+['','W87/A、W87/B、W88/A 的 Luna 答卷为零分短卷。所有原卷均按首评结果收录。','','[选文依据](实验代码/选文依据.md) · [同阶项删减](统计与复核/选题与删项核对.csv) · [6.3 Astra 数值复算](统计与复核/强档物理复算.csv) · [用量](Token消耗.md)','']),encoding='utf8')
if __name__=='__main__':build()
