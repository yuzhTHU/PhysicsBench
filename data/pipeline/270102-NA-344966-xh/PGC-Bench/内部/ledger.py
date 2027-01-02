"""候选题两两初筛。自动标记，不修改材料、筛除题目或读取成绩。"""
from collections import Counter
from itertools import combinations
from math import log, sqrt
from pathlib import Path
import re
from urllib.parse import unquote

import pgc


def _sources(source):
    # 只取明确的题源和版本字段，避免把参考文献当成本题论文。
    url = unquote(source['url'])
    text = (url+' '+source['version']).casefold()
    ids = {pgc.source_key({'source': {'url': url}})}
    ids.update('doi:'+s.rstrip('.,;') for s in re.findall(r'10\.\d{4,9}/[-._;()/:a-z0-9]+', text))
    ids.update('arxiv:'+s for s in re.findall(
        r'(?:arxiv\s*[:.]\s*|arxiv\.org/(?:abs|html|pdf)/)(\d{4}\.\d{4,5}|[a-z.-]+/\d{7})(?!\d)', text))
    return ids


def _vectors(texts):
    # 按字段分别统计字符二元组的 TF-IDF，也比较连续五字集合。
    counts = [Counter(s[i:i+2] for i in range(len(s)-1)) for s in texts]
    df = Counter(w for terms in counts for w in terms)
    for s, terms in zip(texts, counts):
        v = {w:(1+log(n))*(1+log((1+len(texts))/(1+df[w]))) for w,n in terms.items()}
        length = sqrt(sum(x*x for x in v.values()))
        yield s, {w:x/length for w,x in v.items()}, {s[i:i+5] for i in range(len(s)-4)}


def screen(paths, checked=None):
    """传题目目录列表，可复用本轮 {题号: pgc.check 结果}。未预检时也可传快照目录。"""
    cases = {}
    docs = ('public/question.md', 'public/inputs.md')
    for base in map(Path, paths):
        frozen = checked is None and (base/'manifest.json').is_file()
        group = [base/'cases'/k for k in pgc.verify(base)['ids']] if frozen else [base]
        for path in group:
            item = pgc.check(path) if checked is None else checked[path.name]
            source, files = item['card']['source'], item['files']
            data = {h for f,h in files.items() if f.startswith('public/') and f not in docs}
            fields = [pgc.norm(source['title'])]
            for f in docs:
                raw = (path/f).read_bytes()
                pgc.need(pgc.sha(raw)==files[f], '初筛期间题目内容变化 '+path.name)
                fields.append(pgc.norm(re.sub(r'\[([^\]]*)\]\([^)]+\)',r'\1',raw.decode('utf-8-sig'))))
            cases[path.name,item['version']] = (_sources(source),data,fields)

    keys = sorted(cases)
    vectors = [list(_vectors([cases[k][2][i] for k in keys])) for i in range(3)]
    pairs = []
    for i,j in combinations(range(len(keys)),2):
        a,b = keys[i],keys[j]
        why = []
        if a[0]==b[0]:
            why.append('同编号不同版本')
        if cases[a][0] & cases[b][0]:
            why.append('题源标识相同')
        if cases[a][1] & cases[b][1]:
            why.append('公开附件字节相同')
        for field, docs_vec in zip(('论文题名','公开委托','起点说明'), vectors):
            (x,u,g),(y,v,h) = docs_vec[i],docs_vec[j]
            if x and x==y:
                why.append(field+'规范化后相同')
                continue
            cosine = sum(w*v.get(t,0) for t,w in u.items())
            common = len(g & h)
            overlap = common / max(1,len(g)+len(h)-common)
            if cosine >= .70 or overlap >= .35:
                why.append(f'{field}近似（余弦 {cosine:.2f}，五字重合度 {overlap:.2f}）')
        if why:
            pairs.append(dict(left=a[0], right=b[0], reasons=why))
    return pairs
