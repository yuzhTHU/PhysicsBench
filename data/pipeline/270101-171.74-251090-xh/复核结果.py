"""按已归档的答卷、评分和用量复算。仅使用 Python 标准库，不发起模型调用。"""
import csv
import hashlib
import json
import math
import sys
from pathlib import Path
from statistics import mean

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'PGC-Bench'))
import 统计

def read(name):
    return json.loads((root / name).read_text(encoding='utf-8'))

def table(name):
    with (root / name).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def check(condition, item):
    if not condition:
        raise ValueError(item)

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

reports = read('结果/evaluation.json')['results']
summary = read('测量.json')
models = summary['原始']['四档']
questions = table('逐题结果.csv')
logs = table('消耗明细.csv')
manifest = read('公开/manifest.json')['files']
check(len(logs) == len({r['会话'] for r in logs}) == 129, '调用数')
check(len(questions) == len(manifest) == 6, '题目数')
for r in reports:
    path = root / '答卷' / r['participant'] / (r['id'] + '.md')
    check(digest(path) == r['report'], path)
    check(math.isclose(mean(r['final_points']), r['score']), path)
raw = 统计.metrics(reports, models)
final = 统计.final_stats(reports, models)
for r in logs:
    net = int(r['输入']) - int(r['缓存']) + int(r['输出'])
    check(net == int(r['未缓存加输出']), r['会话'])
for q in questions:
    key = q['题号']
    for name, sha in manifest[key].items():
        path = root / '公开' / key / name
        check(digest(path) == sha, path)
    for result, col in [(raw, '原始EDI'), (final, '终审EDI')]:
        check(math.isclose(result['逐题'][key]['EDI'], float(q[col])), key + col)
    used = sum(int(r['未缓存加输出']) for r in logs if r['题号'] == key)
    check(used == int(q['未缓存加输出']), key)
    print(key, f"{final['逐题'][key]['EDI']:.2f}", f"{used:,}")
costs = [int(q['未缓存加输出']) for q in questions]
check(sum(costs) == 1506543 and mean(costs) == summary['用量']['题均'], '合计用量')
for key, result in [('原始', raw), ('终审', final)]:
    check(math.isclose(result['平均EDI'], summary[key]['平均EDI']), key)
    print(key, '平均 EDI', round(result['平均EDI'], 4))
print('平均净 token', mean(costs), '最高', max(costs), '低于 20 万', sum(v < 200000 for v in costs))
