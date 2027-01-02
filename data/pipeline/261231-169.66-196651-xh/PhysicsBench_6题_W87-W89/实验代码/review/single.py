"""One first reader per problem. Preserve every original blind pack for audit."""
from pathlib import Path
import json, re, hashlib
from incident import accepted
from run import hashes
from settings import EFFORT, check_cmd

def require(test, message):
    if not test:
        raise ValueError(message)

def read(path):
    return json.loads(path.read_text())

def packet(p, book, skipped, common):
    """Use the existing random permutation. Never delegate the solver identity list."""
    w=p.parent
    names=read(p/'anon.json')
    out={'common.md':((p/'frozen/rule.md').read_text()+'\n\n'+common).encode()}
    for f in (p/'frozen/details').rglob('*'):
        if f.is_file():out[str(f.relative_to(p/'frozen'))]=f.read_bytes()
    indexes={}
    for k in sorted(book[i,1] for i in range(4) if i not in skipped):
        a=names[k]['blind']
        d=w/'inbox'/k
        text=(d/'pack1.md').read_text()
        prefix='# 匿名号 '+a+'\n\n'+common+'\n\n## 匿名答卷\n\n'
        require(text.startswith(prefix), k)
        out[a+'.txt']=text[len(prefix):].encode()
        indexes[a]=names[k]['m']
        for f in (d/a).rglob('*'):
            if f.is_file():out[str(f.relative_to(d))]=f.read_bytes()
    require(len(indexes)==4-len(skipped), p)
    return indexes,out

def prompt_for(indexes, files):
    intro=(Path(__file__).resolve().parents[1]/'engine/base/frozen/single.txt').read_text()
    parts=[intro,'本题匿名号顺序 '+' '.join(indexes),'## 公共材料',files['common.md'].decode()]
    for a in indexes:
        count=sum(key.startswith(a+'/') for key in files)
        parts.extend([f'## 匿名卷 {a} 附件数 {count}', files[a+'.txt'].decode(),f'## 卷末 {a}'])
    return '\n\n'.join(parts)

def parse(text, ids):
    rows={}
    for row in text.strip().splitlines():
        match=re.fullmatch(r'(V[0-9a-f]{8})[ \t]+([012]{10})[ \t]+([^\t]+)',row.strip())
        require(match is not None,'invalid grade line')
        a,c,note=match.groups()
        require(a in ids and a not in rows and note.strip(),a)
        rows[a]=(c,note)
    require(list(rows)==list(ids),'missing or disordered marks')
    return rows

def first(p,book,skipped,common,dispatch,audit,used):
    w=p.parent
    k='Rate1Batch'+p.name
    d=w/'inbox'/k
    job=w/'jobs'/k
    ids,files=packet(p,book,skipped,common)
    codes=['0'*10]*4
    if not ids:return codes
    prompt=prompt_for(ids,files)
    expected={name:hashlib.sha256(data).hexdigest() for name,data in files.items()}
    if not job.exists():
        require(dispatch is not None,'missing first review')
        if not d.exists():
            d.mkdir()
            for name,data in files.items():
                f=d/name
                f.parent.mkdir(parents=True,exist_ok=True)
                f.write_bytes(data)
            for a in ids:(d/a).mkdir(exist_ok=True)
        require(not any(f.is_symlink() for f in d.rglob('*')) and hashes(d)==expected,k)
        dispatch([(k,d,prompt,'gpt-6.3-astra',EFFORT)])
        audit()
    meta=read(job/'job.json')
    check_cmd(meta['cmd'])
    entry=read(w/'audit.json')[k]
    require(entry['model']=='gpt-6.3-astra' and entry['effort']==EFFORT and accepted(w,k,entry),k)
    require(not any(f.is_symlink() for f in d.rglob('*')) and hashes(d)==expected,k)
    require(meta['initial']==meta['final']==expected and not meta['rc'] and meta['cmd'][-1]==prompt,k)
    require(not hashes(job/'output'),k)
    replies=[e['item']['text'] for e in map(json.loads,(job/'events.jsonl').open())
             if e['type']=='item.completed' and e.get('item',{}).get('phase')=='final_answer']
    require(len(replies)==1 and (job/'reply.md').read_text()==replies[0],k)
    rows=parse(replies[0],ids)
    for a,i in ids.items():codes[i]=rows[a][0]
    used.append(k)
    return codes
