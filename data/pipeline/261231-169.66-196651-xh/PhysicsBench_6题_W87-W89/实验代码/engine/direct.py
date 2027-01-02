"""Collect a final answer without adding another solver turn. Keep raw evidence outside output/."""
import hashlib,json,re
from pathlib import Path

BEGIN='<<<BEGIN-PAPER>>>'
END='<<<END-PAPER>>>'
def digest(data):return hashlib.sha256(data).hexdigest()

def read_events(job):
    events=[json.loads(x) for x in (job/'events.jsonl').read_text().splitlines()]
    replies=[e['item']['text'] for e in events if e['type']=='item.completed'
             and e.get('item',{}).get('phase')=='final_answer']
    return events[-1]['type'] if events else None,replies

def collect(prefix, message):
    msg=message.strip()
    if msg.rstrip('。.!！')=='已交' and prefix.strip():
        return 'file',prefix
    if not (msg.count(BEGIN)==msg.count(END)==1 and msg.startswith(BEGIN+'\n') and msg.endswith('\n'+END)):
        if not prefix and not (BEGIN in msg or END in msg) and len(msg)<280 and msg and '已交' not in msg:
            return 'missing',b''
        raise ValueError('incomplete or unmatched receipt')
    tail=msg[len(BEGIN)+1:-len(END)-1].encode()
    if not tail.strip():raise ValueError('empty submission')
    if prefix:
        if not prefix.strip() or not prefix.endswith(b'\n'):raise ValueError('prefix has no line boundary')
        if tail.lstrip().startswith(prefix.strip()) or any(prefix.rstrip().endswith(tail.lstrip()[:n]) for n in range(96,min(len(prefix),len(tail))+1) if n%4==0):
            raise ValueError('duplicated prefix')
    return ('split' if prefix else 'direct'),prefix+tail

def reconstruct(prefix,status,replies,rc):
    if rc:
        if status!='turn.failed' or not prefix.strip():raise ValueError('failed, no saved work')
        return 'interrupted',prefix
    if status!='turn.completed' or len(replies)!=1:raise ValueError('ambiguous or unfinished reply')
    return collect(prefix,replies[0])

def receipt(mode,prefix,answer,job):
    return dict(mode=mode,events=digest((job/'events.jsonl').read_bytes()),prefix=digest(prefix),
                prefix_bytes=len(prefix),answer=digest(answer),answer_bytes=len(answer))

def capture(key,work,job,meta,rc=0):
    if key.startswith('Rate') and not key.startswith('Rate1Batch'):return
    status,replies=read_events(job)
    if not key.startswith('Solve'):
        if replies:(job/'reply.md').write_text(replies[-1])
        return
    dest=work/'answer.txt'
    try:
        if dest.is_symlink() or (dest.exists() and not dest.is_file()):raise ValueError('unsafe answer path')
        prefix=dest.read_bytes() if dest.exists() else b''
        (job/'original.bin').write_bytes(prefix)
        mode,answer=reconstruct(prefix,status,replies,rc)
        if mode in ('direct','split'):
            # Avoid following an untrusted filename. Replacement remains in the same working directory.
            import tempfile,os
            with tempfile.NamedTemporaryFile(dir=work,delete=False) as f:
                f.write(answer)
            os.replace(f.name,dest)
        meta['delivery']=receipt(mode,prefix,answer,job)
    except (ValueError,OSError) as ex:
        meta['delivery']={'mode':'invalid','reason':str(ex)}

def verify_receipt(job,meta):
    d=meta['delivery']
    if d['mode']=='invalid':raise ValueError((job,d))
    original=job/'original.bin'
    if original.is_symlink():raise ValueError('unsafe prefix')
    prefix=original.read_bytes()
    status,replies=read_events(job)
    mode,answer=reconstruct(prefix,status,replies,meta['rc'])
    dest=job/'output/answer.txt'
    if dest.is_symlink() or d!=receipt(mode,prefix,answer,job) or (dest.read_bytes() if dest.exists() else b'')!=answer:
        raise ValueError('receipt does not match archive '+str(job))
    return d
