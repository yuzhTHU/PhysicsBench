"""Deterministic, pre-solve screening for Im C. No grades or solver calls."""
from physics import root,topos,perm,evaluate,get,put
import random
import numpy as np
pairs={'W87':(9,16),'W88':(11,12),'W89':(8,17)}
def make(name,index):
    cfg={}
    for j,(t,geom) in enumerate(zip('AB',pairs[name])):
        rng=random.Random(98471+int(name[1:])*1000+index*11+j)
        x,y,k=topos[geom];r=max(map(int,x+y))
        assert r==5
        a=lambda lo,hi:rng.randint(lo,hi)/100.
        sign=lambda:rng.choice([-1,1])
        q0=rng.randint(0,k-1)
        q1=rng.choice([u for u in range(k) if u!=q0 and (u+q0)%k!=0])
        old=[t,a(33,158),sign(),sign(),1,sign(),1,*[a(18,60)*sign() for _ in range(6)],a(-225,-175),a(57,172)*sign(),a(48,162)*sign(),r,1,q0,q1]
        cfg[t]=dict(old=old,py=perm(x,r),pz=perm(y,r),order=k,legs='z',delta=a(45,127)*sign(),bias=sign()*a(38,107),branch=2,geom=geom)
    return cfg

def signal(d):
    x=np.array(d['exact']['value'])
    rel={k:abs(np.array(d[k]['value'])/x-1) for k in ('drop_far_single','drop_pulse_single','witness_only')}
    dist=[2,4,8,9,11,12]
    a=rel['drop_far_single'][[7,10]]
    return dict(count=[d[k]['count'] for k in rel],angle_pass=int(sum(a<=.005)),
        transfer=[int(sum(e[dist]>.005)) for e in rel.values()],
        minimum=float(min(abs(x))),precision=d['coarse']['count'])
def passes(r):
    a,b,c=r['count'];x,y,z=r['transfer']
    return a>=10 and b>=10 and c>=9 and x==y==z==6 and r["angle_pass"]>=1 and r['minimum']>=1.e-6 and not r['precision']
def options(w):
    return [make(w.name,j) for j in get(root/'records/screen.json')[w.name]['eligible']]
def generate():
    used={(v['geom'],v['legs'],v['branch']) for cfg in get(root/'records/history.json').values()for v in cfg.values()}
    result={}
    for name in pairs:
        rows=[];eligible=[]
        for n in range(24):
            cfg=make(name,n)
            assert all((v['geom'],v['legs'],v['branch']) not in used for v in cfg.values())
            try:raw=evaluate(cfg,True,False)
            except (AssertionError,ValueError):
                rows.append(dict(index=n,invalid=True));continue
            stats={t:signal(raw[t]['tests'])for t in 'AB'}
            rows.append(dict(index=n,**stats))
            if all(passes(s)for s in stats.values()):
                eligible.append(n)
                if len(eligible)==3:break
        print(name,'tested',len(rows),'eligible',eligible,flush=True)
        assert eligible,name
        result[name]=dict(eligible=eligible,candidates=rows)
        used.update((i,'z',2)for i in pairs[name])
    return result
if __name__=='__main__':
    bank=generate();dst=root/'records/screen.json'
    if dst.exists(): assert get(dst)==bank
    else:put(dst,bank)

