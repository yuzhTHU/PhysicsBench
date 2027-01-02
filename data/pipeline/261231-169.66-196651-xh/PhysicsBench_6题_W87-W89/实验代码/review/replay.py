"""Offline historical transport and IRT test. Makes no new grading calls."""
import json,sys
from pathlib import Path
import flow,single
def replay(root):
    total=0
    for w in sorted(root.glob('W[0-9]*')):
        for t in 'AB':
            p=w/t
            if not (p/'first.json').exists():continue
            mapping=flow.read(p/'anon.json')
            old=flow.read(p/'first.json')
            book={(v['m'],v['g']):k for k,v in mapping.items()}
            public=(w/'inbox'/book[0,1]/'pack1.md').read_text()
            common=public.split('\n\n',1)[1].split('\n\n## 匿名答卷\n\n',1)[0]
            ids,files=single.packet(p,book,set(old['skipped']),common)
            text=single.prompt_for(ids,files)
            grades='\n'.join((w/'jobs'/book[i,1]/'output/marks.tsv').read_text().strip() for i in ids.values())
            rows=single.parse(grades,ids)
            codes=['0'*10]*4
            for a,i in ids.items():
                assert (w/'jobs'/f'Solve{i}{t}/output/answer.txt').read_text()==files[a+'.txt'].decode()
                assert text.count('## 匿名卷 '+a+' ')==1
                codes[i]=rows[a][0]
            assert codes==old['codes']['first'] and flow.fit([dict(first=codes)])[0]['init']==old['first']
            for bad in [grades+'\n'+grades.splitlines()[0],grades.split('\n',1)[-1],grades.replace(next(iter(ids)),'Vffffffff')]:
                try:single.parse(bad,ids)
                except ValueError:pass
                else:raise AssertionError('malformed input accepted')
            print(w.name+t,len(text.encode()),'bytes',len(ids),'rows OK')
            total+=len(ids)
    assert total
    print(total,'existing grades, exact EDI, no live calls')
if __name__=='__main__':replay(Path(sys.argv[1]).resolve())
