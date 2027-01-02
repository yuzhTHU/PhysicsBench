#!/usr/bin/env python3
"""PGC-Bench · 离线交接、六题冻结和逐项评审。Python 3.10+，标准库。"""
import csv, hashlib, io, json, os, re, shutil, sys, tempfile, unicodedata, zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse
from statistics import mean
ROOT=Path(__file__).resolve().parent
DOMAINS=dict(zip(('D'+str(i) for i in range(1,10)),(
    '凝聚态与量子材料','AMO（原子、分子与光物理）与量子信息','粒子与核物理',
    '天体与宇宙学','等离子体与聚变','统计与非平衡物理','流体与湍流','光学与超快物理','软物质与生物物理')))
FIELDS='finding locator breadth depth test alternative near_miss rival available'.split()
AXES=('breadth','depth','validation')
FORMATS={'.md','.txt','.csv','.tsv','.json','.dat','.npy','.npz','.h5','.hdf5','.fits','.parquet','.wav','.png','.tif','.tiff'}
TEXT={'.md','.txt','.csv','.tsv','.json','.dat'}
POLICY='pgc-auto-3'
RULES=('solve.md','grade.md','blind.md')
class Error(ValueError):pass
def need(test,msg):
    if not test:raise Error(str(msg))
def distinct(pairs):
    out={}
    for k,v in pairs:
        need(k not in out,'重复 JSON 字段 '+k)
        out[k]=v
    return out
def parse(s):return json.loads(s,object_pairs_hook=distinct)
def read(p):return parse(p.read_text(encoding='utf-8-sig'))
def encode(v):return (json.dumps(v,indent=2,ensure_ascii=False,sort_keys=True,allow_nan=False)+'\n').encode()
def write(p,v):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(encode(v))
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1048576),b''):h.update(chunk)
    return h.hexdigest()
def norm(s):return re.sub(r'[\W_]+','',unicodedata.normalize('NFKC',s).casefold())
def code(s):
    need(isinstance(s,str) and re.fullmatch('[A-Z][A-Z0-9_-]{1,31}',s),'编号需为大写英文字母开头的 2–32 位大写字母、数字、_ 或 -')
    return s
def strings(x,fields):
    need(isinstance(x,dict),'应为对象')
    for k in fields:
        v=x.get(k)
        need(isinstance(v,str) and v.strip() and not re.match(r'^(?:TODO|待填|请填写|占位|…|TBD)',v.strip(),re.I),'空白或占位字段 '+k)
def clean_name(s):
    p=PurePosixPath(s)
    need(not p.is_absolute() and p.as_posix()==s and all(not k.startswith('.') and not re.search(r'[:\\\x00-\x1f]',k) for k in p.parts) and p.parts,'非法或隐藏路径 '+s)
def tree(root):
    need(root.is_dir() and not root.is_symlink(),f'路径缺失或为链接 {root}')
    out={};seen=set()
    for p in sorted(root.rglob('*')):
        s=p.relative_to(root).as_posix()
        need(not p.is_symlink(),f'拒绝符号链接 {s}')
        if p.name=='.DS_Store' and p.is_file():continue
        clean_name(s)
        key=unicodedata.normalize('NFC',s.casefold())
        need(key not in seen,'文件名冲突 '+s)
        seen.add(key)
        if p.is_dir():continue
        need(p.is_file() and p.stat().st_nlink==1 and p.stat().st_size>0,'空文件、硬链接或特殊文件 '+s)
        out[s]=digest(p)
    return out
def check(path):
    files=tree(path)
    for s in ['public/question.md','public/inputs.md','private/card.json','private/reference.md']:
        need(s in files,'缺文件 '+s)
    need(all(k.startswith(('public/','private/')) for k in files),'题目目录只放 public 和 private')
    card=read(path/'private/card.json')
    strings(card,['id','domain','kind','sufficiency','scope','coverage'])
    need(card['scope'] in ['整篇核心','子任务'],'研究范围只能写整篇核心或子任务')
    need(code(card['id'])==path.name,'编号与目录不一致')
    need(card['domain'] in DOMAINS and card['kind'] in ('理论','实验','计算'),'未知领域或题型')
    src=card.get('source')
    strings(src,['title','url','version','basis'])
    url=urlparse(src['url'])
    need(url.scheme=='https' and url.hostname and not url.username,'题源需为可追溯的 HTTPS 地址')
    cs=card.get('claims')
    need(isinstance(cs,list) and cs,'至少一条有来源的主发现')
    for i,c in enumerate(cs,1):
        strings(c,['id',*FIELDS]);need(c['id']==f'C{i}','发现编号需连续且唯一')
    need(len({norm(c['finding']) for c in cs})==len(cs),'发现重复')
    for c in cs:
        need(norm(c['rival'])!=norm(c['test']),'请分别写最强竞争解释与检验')
    ls=card.get('leaks')
    need(isinstance(ls,list) and all(isinstance(x,str) and len(norm(x))>=3 for x in ls) and len({norm(x) for x in ls})>=2,'至少两条有区分力的私有泄题词')
    warnings=[]
    private_hashes={h for k,h in files.items() if k.startswith('private/')}
    reference=(path/'private/reference.md').read_text(encoding='utf-8-sig')
    paragraphs=[norm(v) for v in re.split(r'\n\s*\n',reference) if len(norm(v))>=55]
    for k in files:
        p=path/k
        if k in ('private/reference.md','public/question.md','public/inputs.md'):
            val=p.read_text(encoding='utf-8-sig')
            need(val.strip() and not re.match(r'^\s*#*\s*(待填|TODO|TBD)',val),'请补全 '+k)
        if not k.startswith('public/'):continue
        need(files[k] not in private_hashes,'公开文件与私有材料字节相同 '+k)
        need(p.name.lower() not in {'card.json','report.md','instructions.md','form.json','private-notes.json'},'公开文件名与评审材料冲突 '+k)
        ext=p.suffix.lower()
        need(ext in FORMATS,'不支持此公开附件格式 '+k)
        need(not re.search(r'(?i)(?:answer|solution|reference|rubric|grader|private|arxiv|target|答案|解答|评[分审]|参考)',k),'疑似泄题文件名 '+k)
        for secret in [src['title'],*ls,*(c['finding'] for c in cs)]:
            need(norm(secret) and norm(secret) not in norm(k),'附件名称含私有词 '+k)
        if ext not in TEXT:
            warnings.append('自动核验二进制元数据、标签与内容 '+k)
            continue
        s=p.read_text(encoding='utf-8-sig')
        if ext=='.json':s+='\n'+json.dumps(parse(s),ensure_ascii=False)
        if ext in ('.csv','.tsv'):
            rows=csv.reader(io.StringIO(s),delimiter=',' if ext=='.csv' else '\t',strict=True)
            header=next(rows,[])
            need(header and len(set(header))==len(header) and all(t.strip() for t in header),'表头缺失或重名 '+k)
            n=0
            for n,row in enumerate(rows,1):need(len(row)==len(header),'表格列宽不一致 '+k+' '+str(n+1))
            need(n,'只有表头 '+k)
        need(not re.search(r'(?i)https?://|arxiv\s*[:.]|10\.\d{4,9}/|file://|/Users/|(?:private|frozen)/|\.{2}/|<script\b|(?:GPT-6|Astra|Luna|EDI\s*[≥=>])',s),'题源、外链、宿主机、模型或越界路径 '+k)
        if ext=='.md':
            for dest in re.findall(r'\]\(([^)#]+)(?:#[^)]*)?\)',s):
                target=(PurePosixPath(k).parent/dest).as_posix()
                need(target.startswith('public/') and target in files,'断开的附件引用 '+target)
        folded=norm(k+'\n'+s)
        need(not any(x in folded for x in paragraphs),'公开材料误贴私有参考段落 '+k)
        for secret in [src['title'],*ls,*(c['finding'] for c in cs)]:
            need(norm(secret) and norm(secret) not in folded,'发现私有词或原文题名 '+k+' '+secret)
        if ext in ('.md','.txt') and re.search(r'证明(?:出|该|存在|下列|以下)|必须(?:用|采用)|依次(?:计算|完成)|先.{0,18}再.{0,18}最后|预期结论|误差[≤<]|复现图|按以下步骤',s):
            warnings.append('自动检查方法或结论暗示 '+k)
        if k=='public/question.md' and len(s)>420:warnings.append('检查是否把输入或解题步骤写进了研究委托')
    return dict(card=card,files=files,version=sha(encode(files)),warnings=warnings)
def source_key(card):
    s=card['source']['url'].lower().split('?')[0].split('#')[0].rstrip('/')
    match=re.search(r'(?:arxiv\.org/(?:abs|html|pdf)/|10\.48550/arxiv\.)(\d{4}\.\d{4,5}|[a-z-]+(?:\.[a-z-]+)?/\d{7})(?:v\d+)?(?:\.pdf)?$',s)
    if match:return 'arxiv:'+match[1]
    doi=re.search(r'/(10\.\d{4,9}/.+)$',s)
    return 'doi:'+doi[1] if doi else s
def intake(path):
    p=path.parent/'registrations'/(path.name+'.json')
    need(not p.is_symlink() and not p.parent.is_symlink(),'登记记录不能为链接')
    if not p.exists():return None
    r=read(p);registration(r)
    need(r.get('id')==path.name,'登记题号与目录不符')
    need(all(re.fullmatch('[a-f0-9]{64}',r.get(f,'')) for f in ('archive_digest','version')),'收件凭据不完整')
    return {k:r[k] for k in ('id','person','domains','archive_digest','version')}
def summary(item):
    card=item['card']
    return dict(id=card['id'],domain=card['domain'],version=item['version'],warnings=item['warnings'],discoveries=len(card['claims']))

def freeze(paths,out):
    need(len(paths)==6 and len(set(p.name for p in paths))==6,'每批恰好六道不同编号的题')
    need(not out.exists() and not out.is_symlink(),'批次已存在，改用新版本目录')
    seen=set();titles=set();items={}
    for path in paths:
        need(not out.resolve().is_relative_to(path.resolve()),'批次目录不能置于题目内')
        obj=check(path);card=obj['card']
        k=source_key(card);t=norm(card['source']['title'])
        need(k not in seen and t not in titles,'同批请用独立论文，发现同一论文的版本或题名重复')
        seen.add(k);titles.add(t);items[path.name]=obj
    out.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        snap=Path(tmp)/'snapshot';snap.mkdir()
        for path in paths:
            for rel,d in items[path.name]['files'].items():
                dest=snap/'cases'/path.name/rel
                dest.parent.mkdir(exist_ok=True,parents=True)
                shutil.copyfile(path/rel,dest)
                need(digest(dest)==d,'冻结中原文件发生变化 '+rel)
        (snap/'prompts').mkdir()
        for fn in RULES:shutil.copyfile(ROOT/'prompts'/fn,snap/'prompts'/fn)
        shutil.copyfile(ROOT/'pgc.py',snap/'pgc.py')
        manifest=dict(mode='automated',policy=POLICY,items=[summary(o) for o in items.values()],hashes=tree(snap))
        write(snap/'manifest.json',manifest)
        snap.rename(out)
    return verify(out)
def verify(out):
    files=tree(out);m=read(out/'manifest.json')
    stamp=files.pop('manifest.json')
    need(files==m['hashes'] and m['policy']==POLICY and m['mode']=='automated','快照与清单不符')
    need(len(m['items'])==len({x['id'] for x in m['items']})==6,'批次大小或编号损坏')
    for it in m['items']:
        o=check(out/'cases'/code(it['id']))
        need(summary(o)==it,'内容与登记不符')
    return dict(manifest=stamp,mode=m['mode'],ids=[it['id'] for it in m['items']])
def review_form(card):
    return dict(claims=[dict(id=c['id'],breadth=None,depth=None,validation=None,verdict='',quote='',why_b='',why_d='',why_v='') for c in card['claims']],affected=[],errors=[],revision='',impact='',check='',extra='',editorial='',fatal=False,route='',reason='',next='')

def score(card,report,r):
    need(isinstance(report,str) and report.strip(),'无有效答卷，不记零分')
    strings(r,['editorial','route','reason','next','revision','impact','check','extra'])
    need(r['revision'] in ('none','minor','claim'),'请区分文字更正和会改变结论的错误')
    need(r['editorial'] in ('ready','major','unsupported') and r['route'] in ('aligned','alternative','input_gap','reference_issue') and type(r.get('fatal')) is bool,'评审状态非法')
    rows=r.get('claims')
    need(isinstance(rows,list) and rows and all(isinstance(c,dict) for c in rows) and [c.get('id') for c in rows]==[c['id'] for c in card['claims']],'漏项、重复或次序不匹配')
    ids=[x['id'] for x in card['claims']]+['extra']
    affected=r.get('affected',[])
    need(isinstance(affected,list) and all(t in ids for t in affected) and len(set(affected))==len(affected),'错误项编号无效')
    need(not affected or r['revision']=='claim','仅结论更正需列明影响项')
    errs=r.get('errors',[])
    need(isinstance(errs,list),'更正定位须为列表')
    for err in errs:
        need(isinstance(err,dict) and err.get('id') in affected,'更正影响项错配')
        strings(err,['why'])
        line=err.get('line')
        need(type(line) is int and 1<=line<=len(report.splitlines()) and len(report.splitlines()[line-1].strip())>=4,'更正行号无效')
    points=[];levels=[]
    for c in rows:
        need(c.get('verdict') in ('met','gap','blocked','different'),'须逐项记录与竞争解释的判别结果')
        strings(c,['why_b','why_d','why_v'])
        a=[c.get(k) for k in AXES]
        need(all(type(t) is int and t in range(5) for t in a),'档位必须为整数 0–4')
        q=c.get('quote')
        need(isinstance(q,str) and (not max(a) and not q or len(q.strip())>=4 and q in report),'引文须逐字存在于报告且至少四字符 '+c['id'])
        levels.append(a)
        points.append((0,0,35,70,100)[min(a)])
    complete=min(points)==100
    conflict=(r['editorial']=='ready' and (r['fatal'] or not complete)) or (complete and (r['editorial']!='ready' or r['fatal']))
    tests=[c['verdict'] for c in rows]
    revision=r['revision']=='claim'
    mismatch=any((p==100)!=(v=='met') for p,v in zip(points,tests))
    pending=(r['route']!='aligned' or conflict or mismatch or revision or
             any(v in ('blocked','different') for v in tests) or card['scope']=='子任务')
    candidate=complete and not pending and not r['fatal'] and r['editorial']=='ready'
    return dict(levels=levels,points=points,scope=card['scope'],tests=tests,revision=r['revision'],candidate=candidate,raw=round(mean(points),2),status='复核' if pending else ('完整' if complete else '部分' if max(points) and not r['fatal'] else '未建立'),
                score=None if pending or r['fatal'] else round(mean(points),2),editorial=r['editorial'],fatal=r['fatal'],route=r['route'])
def combine(card,report,left,right):
    a,b=[score(card,report,r) for r in (left,right)]
    issues=[]
    if card['scope']=='子任务':issues.append('限定子任务，不能推断全篇再发现')
    if any(o['revision']=='claim' for o in (a,b)):issues.append('结论性错误待纠正及核验')
    if any('blocked' in o['tests'] for o in (a,b)):issues.append('核对公开输入或原文疑点')
    if any('different' in o['tests'] for o in (a,b)):issues.append('另审独立发现的等效性')
    if a['tests']!=b['tests']:issues.append('对决定性证据的判断不同')
    if any((t=='met')!=(x==100) for o in (a,b) for t,x in zip(o['tests'],o['points'])):issues.append('证据判断与分档不一致')
    if any(o['status']=='复核' for o in (a,b)):issues.append('替代发现、题源、输入或整体判断冲突')
    if a['status']!=b['status'] or a['editorial']!=b['editorial'] or a['fatal']!=b['fatal']:issues.append('综合意见不一致')
    if any(abs(i-j)>=2 for x,y in zip(a['levels'],b['levels']) for i,j in zip(x,y)):issues.append('单轴相差至少两档')
    if any((x==100)!=(y==100) for x,y in zip(a['points'],b['points'])):issues.append('单项是否达到论文强度有分歧')
    if any(o['fatal'] for o in (a,b)):issues.append('致命错误核实')
    if abs(a['raw']-b['raw'])>15:issues.append('总分分歧')
    if not issues and a['status']=='完整':issues.append('双评完整')
    return dict(reviews=[a,b],issues=issues,score=None if issues else round(mean([a['score'],b['score']]),2),status='复核' if issues else a['status'])
def registration(row):
    strings(row,['person'])
    need(not re.search(r'^[=+@-]|[\r\n]',row['person'].strip()),'请使用姓名或稳定代号')
    ds=row.get('domains')
    need(isinstance(ds,list) and ds and all(isinstance(d,str) and d in DOMAINS for d in ds),'认领单缺少有效领域')
    return row['person'].strip(),ds
def receive(zpath,store):
    """仅接受由 Markdown 交稿工具生成的内部格式。"""
    import stat
    need(not store.is_symlink(),'收件目录不能为链接')
    store.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(zpath) as z,tempfile.TemporaryDirectory(dir=store) as td:
        rows=z.infolist()
        need(len(rows)<=4096 and sum(p.file_size for p in rows)<=300*1024**2,'附件太大，请改为目录交接')
        seen=set()
        for p in rows:
            s=p.filename;clean_name(s)
            key=unicodedata.normalize('NFC',s.casefold())
            need(key not in seen and p.orig_filename==s and not p.is_dir(),'路径重复或格式错误 '+s)
            need(stat.S_IFMT(p.external_attr>>16) in (0,stat.S_IFREG) and not p.flag_bits&1,'链接或非常规压缩条目')
            seen.add(key)
        need('registration.json' in z.namelist(),'缺认领信息')
        obj=parse(z.read('registration.json'))
        author,ds=registration(obj);key=code(obj['id'])
        target=store/key
        rec=store/'registrations'/(key+'.json')
        need(not rec.parent.is_symlink() and not target.exists() and not target.is_symlink() and not rec.exists(),'编号已存在或路径为链接，请先核对')
        for p in rows:
            s=p.filename
            if s=='registration.json':continue
            parts=s.split('/')
            need(len(parts)==3 and parts[0]==key and (parts[1]=='public' or '/'.join(parts[1:]) in ('private/card.json','private/reference.md')),'作者包含额外文件 '+s)
            dest=Path(td)/s;dest.parent.mkdir(parents=True,exist_ok=True)
            with z.open(p) as src,dest.open('xb') as dst:shutil.copyfileobj(src,dst)
        case=Path(td)/key
        item=check(case)
        need(item['card']['domain'] in ds,'未认领主领域')
        write(rec,dict(obj,version=item['version'],archive_digest=digest(zpath)))
        case.rename(target)
        return dict(**summary(item),author=author,domains=ds)
