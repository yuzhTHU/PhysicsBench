#!/usr/bin/env python3
"""PGC-Bench · 从六份 Markdown 题目到匿名双评。Python 3.10+，仅用标准库。"""
import argparse,csv,json,os,re,shutil,subprocess,sys,tempfile,zipfile
from pathlib import Path
sys.dont_write_bytecode=True
HOME=Path(__file__).resolve().parent
LIB=HOME/'内部'
sys.path.insert(0,str(LIB))
import pgc,intake,panel,ledger,adapter
from pgc import need,read,write,digest,tree,sha,encode

def protocol():
    return {str(p.relative_to(HOME)):digest(p) for p in [*sorted(HOME.glob('*.py')),*sorted(LIB.glob('*.py')),*sorted((LIB/'prompts').glob('*.md'))]}

def inspect_one(folder):
    with tempfile.TemporaryDirectory() as tmp:
        s=intake.pack(folder,Path(tmp)/'author.zip')
        return {key:value for key,value in s.items() if key not in ('file','sha256')}

def prepare(root,folders):
    need(len(folders)==6,'每次恰好准备六题')
    need(not root.exists() and not any(root.resolve().is_relative_to(f.resolve()) for f in folders),'请用独立的新批次目录')
    root.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root.parent) as temp:
        work=Path(temp)/'run'
        incoming=work/'原题'
        cases=[];index={};titles=set();papers=set()
        for i,path in enumerate(folders):
            archive=Path(temp)/f'{i}.zip'
            intake.pack(path,archive)
            rec=pgc.receive(archive,incoming)
            key=rec['id'];case=incoming/key
            obj=pgc.check(case);c=obj['card'];src=pgc.source_key(c);title=pgc.norm(c['source']['title'])
            need(src not in papers and title not in titles,'同一论文不能重复计入本批 '+key)
            papers.add(src);titles.add(title)
            box=work/'盲查'/key
            shutil.copytree(case/'public',box,ignore=shutil.ignore_patterns('.DS_Store'))
            shutil.copyfile(LIB/'prompts/blind.md',box/'instructions.md')
            index[key]=dict(version=obj['version'],blind=tree(box),author=rec['author'],warnings=rec['warnings'])
            cases.append(case)
        flagged=ledger.screen(cases)
        need(not flagged,'同批输入高度相似，自动退回 '+str(flagged))
        manifest=dict(questions=index,tools=protocol(),overlap=flagged,registry=tree(incoming/'registrations'))
        write(work/'版本.json',manifest)
        for key,v in index.items():
            write(work/'核对'/(key+'.json'),dict(题号=key,版本=digest(work/'版本.json'),盲查人='',盲查试算='',科学复核人='',原文与公开条件核对='',技术复核人='',正反例与资源核对='',近满分对照='',等效证据='',通过=False))
        work.rename(root)
    return dict(题号=list(index),相似题提示=flagged,提醒={k:v['warnings'] for k,v in index.items() if v['warnings']},下一步='按题分发盲查目录，在核对目录记录科学与技术检查。')

def verify_inputs(root):
    index=read(root/'版本.json')
    need(index['tools']==protocol(),'流程或指令已变动，请使用原版或开新批次')
    need(tree(root/'原题/registrations')==index['registry'],'收件记录已变更')
    need(len(index['questions'])==6,'必须是同一组六题')
    for key,v in index['questions'].items():
        folder=root/'原题'/pgc.code(key)
        need(pgc.check(folder)['version']==v['version'] and tree(root/'盲查'/key)==v['blind'],'题目或盲查包已改动 '+key)
    return index

def freeze(root):
    idx=verify_inputs(root)
    for k,v in idx['questions'].items():
        f=read(root/'核对'/(k+'.json'))
        need(f['题号']==k and f['版本']==digest(root/'版本.json'),'核对表与批次不符 '+k)
        pgc.strings(f,['盲查人','盲查试算','科学复核人','原文与公开条件核对','技术复核人','正反例与资源核对','近满分对照','等效证据'])
        need(pgc.norm(f['近满分对照'])!=pgc.norm(f['等效证据']),'须分别核对删证反例及不同路线的有效证据')
        people=[pgc.norm(s) for s in (f['盲查人'],f['科学复核人'],f['技术复核人'],v['author'])]
        need(all(people) and people[-1] not in people[:3] and people[1]!=people[2],'作者需回避，科学和技术意见需独立 '+k)
        need(f.get('通过') is True,'尚未通过 '+k)
    need(not any((root/k).exists() for k in ['冻结','公开','批次.json','答卷','回执']),'批次已经冻结或目录冲突')
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        t=Path(tmp)
        spec=pgc.freeze([root/'原题'/k for k in idx['questions']],t/'冻结')
        panel.materialize(t/'冻结',t/'公开')
        data=dict(snapshot=spec,checks=tree(root/'核对'),version=digest(root/'版本.json'),public=tree(t/'公开'))
        write(t/'批次.json',data)
        for f in ('冻结','公开','批次.json'):(t/f).rename(root/f)
    (root/'答卷').mkdir()
    for j in ('J1','J2','J3'):(root/'回执'/j).mkdir(parents=True)
    return dict(批次摘要=digest(root/'批次.json'),题号=spec['ids'],下一步='只将公开中的单题文件夹交给研究者，每人每题独立一次。')

def locked(root):
    meta=read(root/'批次.json')
    need(digest(root/'版本.json')==meta['version'] and read(root/'版本.json')['tools']==protocol(),'核对版本或运行程序变化')
    need(tree(root/'核对')==meta['checks'] and tree(root/'公开')==meta['public'],'核对材料或公开输入漂移')
    need(pgc.verify(root/'冻结')==meta['snapshot'],'冻结版本不符')
    return meta['snapshot']

def assign(root,manual):
    locked(root)
    result=panel.assign(root/'冻结',root/'答卷',root/'分卷',manual)
    write(root/'分卷摘要.json',dict(index=result['index_sha256']))
    return result

def verify_jobs(root):
    locked(root)
    need(digest(root/'分卷/private.json')==read(root/'分卷摘要.json')['index'],'分卷索引已改动')
    meta=read(root/'分卷/private.json')
    for row in meta['entries']:
        paper=root/'答卷'/row['participant']/(pgc.code(row['id'])+'.md')
        need(sha(paper.read_text(encoding='utf-8-sig').encode())==row['sha256'],'分卷后答卷有变')
    return meta

def third_jobs(root):
    verify_jobs(root)
    return panel.join(root/'冻结',root/'分卷',root/'回执',root/'临时核验结果',plan_only=True)

def parse_form(raw,box=None):
    txt=raw.decode('utf-8-sig').strip()
    if txt.startswith(('```json','```\n')) and txt.endswith('```'):
        txt=txt.split('\n',1)[1][:-3].strip()
    f=pgc.parse(txt)
    if box is not None:
        lines=(box/'report.md').read_text().splitlines()
        for c in f['claims']:
            if 'line' not in c:continue
            n=c['line']
            need(type(n) is int and 0<=n<=len(lines),'引文行号越界')
            q=lines[n-1].strip() if n else ''
            need(not c.get('quote') or c['quote'] in q,'引文与行号冲突')
            if not c.get('quote'):c['quote']=q
    return f

def join(root):
    m=verify_jobs(root)
    missing=[]
    for row in m['entries']:
        for role,t in row['tickets'].items():
            if not (root/'回执'/role/(t['ticket']+'.json')).is_file():
                missing.append(role+'/'+t['ticket'])
    need(not missing,'待收回执，未按零分计 '+', '.join(missing))
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        out=Path(tmp)/'results'
        need(not (root/'结果').exists(),'已存在汇总，不覆盖')
        panel.join(root/'冻结',root/'分卷',root/'回执',out)
        summary=read(out/'evaluation.json')
        out.rename(root/'结果')
    return dict(卷数=len(summary['results']),待办=0,无效题=sorted(set(r['id'] for r in summary['results'] if r['score'] is None)),位置=str(root/'结果'))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='action',required=True)
    one=sub.add_parser('检查',help='检查一份 Markdown 投稿');one.add_argument('folder',type=Path)
    for name,help_text in [('准备','接收六份题目并生成盲查包'),('冻结','核对同一版本并导出单题公开包'),('作答','可选，调用已有本地运行器'),('分卷','匿名双评分卷'),('盲核','双评后列出需要的匿名第三票'),('汇总','核对双评与缺项')]:
        c=sub.add_parser(name,help=help_text);c.add_argument('batch',type=Path)
        if name=='准备':c.add_argument('folders',type=Path,nargs=6)
        if name=='分卷':c.add_argument('--手工收卷',dest='manual',action='store_true')
        if name=='作答':
            c.add_argument('label')
            c.add_argument('settings');c.add_argument('command',nargs=argparse.REMAINDER)
    a=p.parse_args();op=a.action
    if op=='检查':return inspect_one(a.folder)
    root=a.batch.resolve()
    if op=='准备':return prepare(root,a.folders)
    if op=='冻结':return freeze(root)
    if op=='分卷':return assign(root,a.manual)
    if op=='盲核':return dict(J3=[e['arbiter']['ticket'] for e in third_jobs(root)])
    if op=='汇总':return join(root)
    locked(root)
    return adapter.run(root/'公开',root,a.label,a.settings,a.command)

if __name__=='__main__':
    try:
        result=main()
        print(json.dumps(result,ensure_ascii=False,indent=2))
        if result.get('待核') or result.get('missing'):sys.exit(2)
    except (ValueError,TypeError,AttributeError,KeyError,OSError,csv.Error,zipfile.BadZipFile) as e:
        sys.exit('未通过 · '+str(e))
