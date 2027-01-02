"""Independent of model providers. Run on the coordinator's machine. Does not call models."""
from pathlib import Path
import json,shutil,sys,secrets,csv,io,tempfile,re,os
from statistics import mean
import pgc,routing
from pgc import need,read,write,check,verify,digest,sha,tree,encode

def review_materials(private,public,box):
    """Private UTF-8 evidence stays in one flat, non-executable grade-only file."""
    texts={};request=[]
    for rel in tree(private):
        if rel in ('card.json','reference.md'):continue
        # Never bundle authoring workspaces, raw articles, identities or other reviews.
        if re.search(r'(?i)(^|/)(?:authors?(?=[./]|$)|authoring|draft|source|raw|papers?|original|registrations?|contacts?|identity|roster|approvals?|report|reviews?|returns?|form|private|j1|j2|r[0-9a-f]{20})(?:[./_-]|$)',rel):continue
        p=private/rel
        if p.suffix.lower() in pgc.TEXT:
            try:
                s=p.read_bytes().decode('utf-8-sig')
                if '\0' not in s and not s.startswith('#!'):
                    texts[rel]=s
                    continue
            except UnicodeDecodeError:pass
        request.append(rel)
    return dict(public=public,texts=texts,request=request,
                reference_sha256=digest(box/'reference.md'),
                instructions_sha256=digest(box/'instructions.md'))

def ticket_binding(box):
    need(re.fullmatch(r'R[0-9a-f]{20}',box.name),'非法票号')
    need((box/'private-notes.json').is_file(),'缺本票复核材料，请使用当前版本重新分卷')
    return dict(ticket=box.name,report_sha256=digest(box/'report.md'),
                card_sha256=digest(box/'card.json'),materials_sha256=digest(box/'private-notes.json'))

def ticket_form(box):
    """Produce a blank receipt bound to exactly this anonymous ticket."""
    return dict(pgc.review_form(read(box/'card.json')),binding=ticket_binding(box))

PROBES={
    'J1':'验算时从起始条件独立推出承载主要结论的关系，优先查归一化、符号、适用域或守恒律。',
    'J2':'验算时优先从答卷公式另算一个支撑结论的非平凡表值或参数例，写出参数、报告值与复算值。没有数表则代入能区分竞争解释的特例。',
    'J3':'验算时选最可能改变摘要的一个定量预言，尽量绕开答卷中间推导，用独立极限、替代积分或反例核实。'
}
def grade_instructions(original,role):
    need(role in PROBES,'缺少评阅任务设置')
    return original.rstrip()+'\n'+PROBES[role]+'仅将上述要求用于选择核算对象，三轴标准一致。把核算和对摘要的影响写入 check，不能以未核算为已验证。末位误差与证据缺项不等于主张错误。\n'

def job(snapshot,key,jobdir,stage='solve',report=None,role=None):
    folder=snapshot/'cases'/key
    jobdir.mkdir(parents=True,exist_ok=False)
    public=tree(folder/'public')
    for rel,h in public.items():
        dest=jobdir/rel
        dest.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(folder/'public'/rel,dest)
        need(digest(dest)==h,'输入漂移')
    shutil.copyfile(snapshot/'prompts'/(stage+'.md'),jobdir/'instructions.md')
    if stage=='grade':
        p=jobdir/'instructions.md'
        p.write_text(grade_instructions(p.read_text(),role))
        for f in ['card.json','reference.md']:shutil.copyfile(folder/'private'/f,jobdir/f)
        (jobdir/'report.md').write_bytes(report)
        write(jobdir/'private-notes.json',review_materials(folder/'private',public,jobdir))
def materialize(snapshot,dest):
    info=verify(snapshot)
    need(not dest.resolve().is_relative_to(snapshot.resolve()),'禁止写入快照')
    dest.mkdir(parents=True)
    for key in info['ids']:job(snapshot,key,dest/key)
    public=expected(snapshot,info)
    need(all(tree(dest/k)==v for k,v in public.items()),'导出版本变化')
    write(dest/'manifest.json',dict(files=public))
    return dict(**info,public_manifest=digest(dest/'manifest.json'))
def expected(snapshot,info):
    return {k:dict(tree(snapshot/'cases'/k/'public'),**{'instructions.md':digest(snapshot/'prompts/solve.md')}) for k in info['ids']}
def reports(snapshot,folder,manual=False):
    info=verify(snapshot)
    keys=set(info['ids']);public=expected(snapshot,info)
    need(folder.is_dir() and not folder.is_symlink(),'答卷目录缺失')
    for p in sorted(folder.iterdir()):
        if p.name=='.DS_Store':continue
        need(p.is_dir() and not p.is_symlink() and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*',p.name),'每个模型或人使用独立英文数字代号目录')
        fs=tree(p)
        log=folder.parent/'logs'/p.name
        if log.exists() or not manual:
            need(log.is_dir() and not log.is_symlink(),'未见运行日志。人工核对公开包和答卷后可显式指定 --手工收卷')
            rec=read(log/'protocol.json')
            need(rec['participant']==p.name and rec['files']==public,'公开包版本或参与编号不符')
        need(set(fs)=={k+'.md' for k in keys},f'{p.name} 未齐六题或含其他文件。未提交应单列，勿用零分填补')
        for k in sorted(keys):
            f=p/(k+'.md')
            if log.exists() or not manual:
                meta=read(log/(k+'.json'))
                need(meta['files']==public[k] and meta['submitted'] is True and meta['rc']==0 and meta['report_sha256']==digest(f),'答卷与原始回执不符')
            text=f.read_text(encoding='utf-8-sig')
            need(text.strip() and '\x00' not in text,'无可读答卷 '+str(f))
            need(not re.search(r'(?im)^(?:model|模型|身份|作者|作答者)\s*[:：]|(?:as (?:an? )?(?:chatgpt|language model)|我是[^\n]{0,12}(?:GPT|Qwen|DeepSeek|千问))',text),'疑似带有作者身份，请核验盲化副本 '+str(f))
            yield k,p.name,text
def assign(snapshot,folder,out,manual=False):
    info=verify(snapshot)
    need(not out.exists() and not any(out.resolve().is_relative_to(p.resolve()) for p in (snapshot,folder)),'评阅目录已存在或与输入重叠')
    rows=list(reports(snapshot,folder,manual))
    need(rows,'无齐套答卷')
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as td:
        dest=Path(td)/'panel'
        entries=[];used=set()
        for k,p,text in rows:
            record=dict(id=k,participant=p,sha256=sha(text.encode()),tickets={})
            for role in ('J1','J2','J3'):
                t='R'+secrets.token_hex(10)
                need(t not in used,'票号重复，请重新分卷')
                used.add(t)
                box=dest/role/t
                job(snapshot,k,box,'grade',text.encode(),role)
                write(box/'form.json',ticket_form(box))
                ticket=dict(ticket=t,files=tree(box))
                if role=='J3':record['arbiter']=ticket
                else:record['tickets'][role]=ticket
            entries.append(record)
        secrets.SystemRandom().shuffle(entries)
        write(dest/'private.json',dict(protocol=info,manual=manual,entries=entries))
        dest.rename(out)
    return dict(index_sha256=digest(out/'private.json'),reports=len(rows),tickets=2*len(rows),message='仅分发 J1、J2 中各自任务。请用独立目录交回 票号.json，勿改原任务。')
def join(snapshot,panel,returns,out,plan_only=False):
    info=verify(snapshot)
    m=read(panel/'private.json')
    need(m['protocol']==info,'快照版本不符')
    need(not out.exists() and not any(out.resolve().is_relative_to(p.resolve()) for p in (snapshot,panel,returns)),'结果目录已存在或与输入重叠')
    results=[];used=set()
    for entry in m['entries']:
        k=pgc.code(entry['id']);need(k in info['ids'],'未知题号')
        card_path=snapshot/'cases'/k/'private/card.json'
        card=read(card_path)
        reviews=[]
        for role in ('J1','J2'):
            t=entry['tickets'][role]
            need(re.fullmatch('R[0-9a-f]{20}',t['ticket']) and t['ticket'] not in used,'非法或重复票号')
            used.add(t['ticket'])
            box=panel/role/t['ticket']
            need(tree(box)==t['files'],'匿名包已被改写')
            report=(box/'report.md').read_text()
            binding=ticket_binding(box)
            need(binding['report_sha256']==entry['sha256'] and sha(report.encode())==entry['sha256'],'答卷不一致')
            need(binding['card_sha256']==digest(card_path),'发现卡与冻结版本不符')
            r=returns/role/(t['ticket']+'.json')
            need(r.is_file() and not r.is_symlink() and r.stat().st_nlink==1,'未收到独立回执 '+str(r))
            receipt=read(r)
            need(isinstance(receipt,dict) and receipt.get('binding')==binding,
                 '回执与票号、报告、发现卡或复核材料不匹配，请核对原始评审包 '+t['ticket'])
            reviews.append(receipt)
        results.append(dict(id=k,participant=entry['participant'],report=entry['sha256'],forms=reviews,**pgc.combine(card,report,*reviews)))
    need(len(results)==len({(r['participant'],r['id']) for r in results})>0,'重复或缺少答卷')
    need(all({x['id'] for x in results if x['participant']==p}==set(info['ids']) for p in {x['participant'] for x in results}),'结果未齐')
    for row in results:
        for form in row['forms']:
            box=panel/('J1' if form is row['forms'][0] else 'J2')/form['binding']['ticket']
            routing.check_form(form,(box/'report.md').read_text())
    routing.schedule(results)
    jobs=[(r,e) for r,e in zip(results,m['entries']) if r['stage'] in ('仲裁','抽检')]
    needed={e['arbiter']['ticket'] for _,e in jobs}
    need(len(needed)==len(jobs) and not (needed&used),'第三票重复')
    actual={f.stem for f in (returns/'J3').glob('*.json')}
    need(actual<=needed,'存在未指派的第三票')
    if plan_only:return [dict(e,objections=routing.challenges(r),context_sha256=routing.bind(r)) for r,e in jobs]
    need(actual==needed,'缺独立盲核或抽检，先运行评阅 J3 '+','.join(sorted(needed-actual)))
    for r,e in zip(results,m['entries']):
        third=None
        if r['stage'] in ('仲裁','抽检'):
            ticket=e['arbiter']
            box=panel/'J3'/ticket['ticket']
            need(tree(box)==ticket['files'],'第三票材料变化')
            binding=ticket_binding(box)
            need(binding['report_sha256']==r['report'] and binding['card_sha256']==digest(snapshot/'cases'/r['id']/'private/card.json'),'第三票错配')
            ret=returns/'J3'/(box.name+'.json')
            need(ret.is_file() and not ret.is_symlink() and ret.stat().st_nlink==1,'第三票回执不独立')
            f=read(ret)
            need(f.get('binding')==binding,'盲核绑定错误')
            routing.check_form(f,(box/'report.md').read_text())
            third=(pgc.score(read(box/'card.json'),(box/'report.md').read_text(),f),f)
        routing.finish(r,third)
    invalid=routing.reconcile(results)
    results.sort(key=lambda r:(r['participant'],r['id']))
    write(out/'evaluation.json',dict(protocol=info,manual=m['manual'],index=digest(panel/'private.json'),results=results))
    with (out/'逐卷结果.csv').open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['编号','作答代号','甲逐项','乙逐项','范围','甲逐项判别','乙逐项判别','甲更正','乙更正','分流','第三票','状态','自动终分','分歧记录','原复核触发'])
        for r in results:w.writerow([r['id'],r['participant'],*[str(s['points']) for s in r['reviews']],r['reviews'][0]['scope'],*['/'.join(s['tests']) for s in r['reviews']],*[s['revision'] for s in r['reviews']],r['stage'],str(r.get('third',{}).get('points','')),r['status'],r['score'],' / '.join(r['uncertainty']),' / '.join(r['legacy_issues'])])
    import diagnose
    totals={k:sum(r['id']==k for r in results) for k in info['ids']}
    (out/'评审诊断.md').write_text(diagnose.markdown(info,results,totals),encoding='utf-8')
    return dict(reports=len(results),pending=0,invalid=sorted(invalid),file=str(out/'逐卷结果.csv'))
