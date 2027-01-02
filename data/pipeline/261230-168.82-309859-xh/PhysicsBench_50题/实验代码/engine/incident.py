from pathlib import Path
import json
def accepted(w,j,a):
 w=Path(w)
 if a['other_temp']:return False
 errors={k for k,v in a['checks'].items() if not v}
 if not errors:return True
 p=w/'incidents.json'
 if errors!={'complete'} or not j.startswith('Solve') or not p.exists():return False
 i=json.loads(p.read_text()).get(j);d=w/'jobs'/j
 if not i or i['type']!='platform' or not i['rc']: return False
 r=json.loads((d/'events.jsonl').read_text().strip().splitlines()[-1])
 return (r.get('type')=='turn.failed' and r.get('error',{}).get('message')==i['reason']
   and json.loads((d/'job.json').read_text())['rc']==i['rc']
   and (d/'output/answer.txt').stat().st_size==i['answer_bytes']>0)
