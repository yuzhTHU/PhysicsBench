import json
from pathlib import Path
def capture(key,work,job,meta):
 if key.startswith(('Rate','Solve')):return
 replies=[x['item']['text'] for x in map(json.loads,(job/'events.jsonl').open()) if x['type']=='item.completed' and x.get('item',{}).get('phase')=='final_answer']
 if replies:(job/'reply.md').write_text(replies[-1])
