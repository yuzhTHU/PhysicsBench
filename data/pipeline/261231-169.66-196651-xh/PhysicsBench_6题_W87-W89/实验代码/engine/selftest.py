"""Offline checks only. No subprocess here may run the Codex CLI."""
import sys,os,json,subprocess,tempfile,shutil,ast
from pathlib import Path
from settings import EFFORT,check_cmd,check_spec
from physics import root,get,evaluate
from selection import options,signal,passes
sys.path.insert(0,str(root/'review'))
import flow
assert __debug__ and EFFORT=='medium'
for p in [*root.glob('engine/*.py'),*root.glob('review/*.py')]:
 if p.name=='selftest.py':continue
 tree=ast.parse(p.read_text())
 keys={node.slice for node in ast.walk(tree) if isinstance(node,ast.Subscript)}
 values=[x.value for x in ast.walk(tree) if x not in keys and isinstance(x,ast.Constant) and isinstance(x.value,str)]
 assert not set(values).intersection({'high','xhigh','max','ultra','low'}),p
for x in ['high','xhigh','low']:
 for fn,arg in [(check_cmd,['--effort',x]),(check_spec,('Control','path','prompt','gpt-6.3-astra',x))]:
  try:fn(arg)
  except ValueError:pass
  else:raise AssertionError('effort guard')
q=flow.fit([dict(first=['2100000000', '2200110101', '2200110101', '2212111211'])])[0]
assert q['init']['valid'] and q['review']['joint']
s=get(root/'records/history.json')
assert set(s)=={f'W{n}'for n in range(49,87)}
seen={(v['geom'],v['legs'],v['branch']) for a in s.values() for v in a.values()}
assert len(seen)==76
legal=0
for cfg in options(root/'W87'):
 assert all((v['geom'],v['legs'],v['branch'])not in seen for v in cfg.values())
 try:ref=evaluate(cfg,False,False)
 except (AssertionError,ValueError):continue
 if all(r['tests'][k]['count']>=5 for k in ['drop_far_single','drop_pulse_single']for r in ref.values()):legal+=1
assert legal
for n in range(87,90):
 variants=options(root/f'W{n}')
 assert len(variants)==3
 for cfg in variants:
  assert all(c['branch']==2 and c['old'][16:18]==[5,1] and c['legs']=='z' for c in cfg.values())
  assert all((c['geom'],c['legs'],c['branch']) not in seen for c in cfg.values())
 seen.update((c['geom'],c['legs'],c['branch']) for c in variants[0].values())
assert len(seen)==82
# Test an interrupted controller and a changed effort in a temporary directory.
import run
with tempfile.TemporaryDirectory() as td:
 run.base=Path(td)
 job=run.base/'jobs/Control';job.mkdir(parents=True)
 (job/'job.json').write_text(json.dumps({'cmd':['--effort','high']}))
 try:run.batch([])
 except ValueError:pass
 else:raise AssertionError('resuming the wrong experiment')
print('Offline checks OK. Effort, resume, original fit, unique history and eligible pairs:',legal)
