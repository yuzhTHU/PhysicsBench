"""Replay previous answers into a temporary directory. No model calls."""
from pathlib import Path
import json,sys,tempfile,shutil
from direct import capture,verify_receipt,BEGIN,END
def check(prefix,msg,expected,mode,status='turn.completed',rc=0):
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)
        work=p/'work';work.mkdir()
        if prefix:(work/'answer.txt').write_bytes(prefix)
        job=p/'Solve3A';job.mkdir()
        ev=[{'type':'item.completed','item':{'type':'agent_message','phase':'final_answer','text':msg}},{'type':status}]
        (job/'events.jsonl').write_text('\n'.join(map(json.dumps,ev)))
        meta={'rc':rc}
        capture(job.name,work,job,meta,rc)
        assert meta['delivery']['mode']==mode,(meta,mode)
        shutil.copytree(work,job/'output')
        if mode!='invalid':
            assert verify_receipt(job,meta)['mode']==mode
            assert (job/'output/answer.txt').read_bytes()==expected
            (job/'output/answer.txt').write_bytes(expected+b'!')
        try:verify_receipt(job,meta)
        except ValueError:pass
        else:raise AssertionError('invalid or tampered receipt accepted')

def envelope(x):return BEGIN+'\n'+x.decode()+'\n'+END
if __name__=='__main__':
    assert __debug__
    files=sorted(Path(sys.argv[1]).glob('W*/jobs/Solve??/output/answer.txt'))
    assert len(files)==24
    for p in files:
        body=p.read_bytes()
        i=body.rfind(b'\n',0,len(body)//2)+1
        check(b'',envelope(body),body,'direct')
        if i:check(body[:i],envelope(body[i:]),body,'split')
        check(body,'已交',body,'file')
        check(body,envelope(body),None,'invalid')
        check(b'',BEGIN+'\ntruncated',None,'invalid')
        check(b'',envelope(body),None,'invalid','turn.failed',1)
    print('24 original papers. Direct, segmented, file, duplicate, interruption and tampering checks passed.')
