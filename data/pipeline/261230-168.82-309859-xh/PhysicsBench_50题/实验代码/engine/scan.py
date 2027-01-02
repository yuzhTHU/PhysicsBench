"""Compact offline evidence index for human review. Never changes a score."""
from pathlib import Path
import json,csv
from quota import here
def scan():
 rows=list(csv.reader((here/'records/判断.tsv').open(),delimiter='\t'));done={r[0] for r in rows}
 for w in sorted(here.glob('W*/decision.json')):
  for t in 'AB':
   k=w.parent.name+'/'+t
   if k in done:continue
   r=json.loads((w.parent/t/'results.json').read_text())['rows'][-1]
   print(k,r['rated'],r['r1'],r['r2'],r['note1'][:166] if r['rated']!=100 else '',r['note2'][:105] if r['rated']!=100 else '')
if __name__=='__main__':scan()
