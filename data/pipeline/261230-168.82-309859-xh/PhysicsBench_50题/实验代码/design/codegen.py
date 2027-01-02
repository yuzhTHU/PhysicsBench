from pathlib import Path
p=Path('design/fourier.base')
s=p.read_text()
s=s.replace(s.splitlines()[3],'CONFIG = {}')
s=s.replace('def metric_data(h,alpha,beta,gamma):','def metric_data(h,alpha,beta,legs):')
s=s[:s.index('        if mode=="no_mirror"')]+"""        if 'y' not in legs:J=M
        if 'z' not in legs:K=N
        R=np.kron(A,B)
        return D,D.T@R@D,D.T@np.kron(M,N),D.T@np.kron(J,K),A,B
"""+s[s.index('    def wedge(i,j):'):]
s=s.replace('=CONFIG[tag]',"=CONFIG[tag]['old'][1:]").replace('        h,coef=1,1',"""        cfg=CONFIG[tag]
        phi+=new*cfg['delta']
        h,coef=1,1""").replace("Rprod,Dprod,gram,Tw,Gy,Gz=metric_data(split,alpha,beta,(.81,1.08)[rev])","Dprod,gram,Ta,Tb,Gy,Gz=metric_data(split,alpha,beta,cfg['legs'])")
s=s[:s.index("        a,b,c=[(Aprod")]+"""        k=cfg['order']
        def power(g,j):
            res=list(range(copies))
            for i in range(j):res=[g[t] for t in res]
            return res
        total=np.zeros_like(Aprod)
        raw={(y,z):(Aprod@np.kron(Gy if y else np.eye(9),Gz if z else np.eye(9))).reshape((9,)*4) for y in (0,1) for z in (0,1)}
        for j in range(1,k//2+1):
            py,pz=power(cfg['py'],j),power(cfg['pz'],j)
            args=[]
            for dst in range(1,copies):
                a,b=py.index(dst),pz.index(dst)
                args.extend([raw[bool(a),bool(b)],[dst,dst+copies,a,b+copies]])
            args.append([py.index(0),pz.index(0)+copies,0,copies])
            T=np.einsum(*args,optimize=('optimal',9**6)).reshape(81,81)
            piece=np.exp(-2j*np.pi*q*j/k)*T
            total+=(piece+piece.conj().T)*(.5 if 2*j==k else 1)
        if mode=='transpose':total=total.T
        A0=Ta@total@Ta.conj().T
        Ac=Tb@total@Tb.conj().T
        As=1j*Tb@total@Ta.conj().T
        coeffs=[(z0**(copies-1)*gram+(A0+Ac)/2)/k,(A0-Ac)/(2*k),(As+As.conj().T)/(2*k)]
        if mode=='witness_only':lower={key:val for key,val in lower.items() if len(key)!=2}
        def inner(left,right):
            return sum(factor*(z@metric@x.conj().T) for factor,z,x in terms(left,right))
        L=len(weights)+1
        rt=np.sqrt(weights)
        out=np.zeros((3,L,L),complex)
        check=np.zeros(3,complex)
        for i,E in enumerate(coeffs):
            metric=E.T
            out[i,0,0]=inner(lower,lower)[0,0]
            out[i,1:,0]=inner(lower,upper)[:,0]*rt
            out[i,0,1:]=out[i,1:,0].conj()
            out[i,1:,1:]=inner(upper,upper)*np.outer(rt,rt)
            if m==1 and not new:
                left={(B,):[('02',.5j*wedge(A,N),(1-1j*v,))]}
                right={(B,):[('21',1j*np.exp(1j*phi)*tri(0,4,H),(1j*v*(1-1j*v),))]}
                check[i]=t1@inner(left,right)[:n,0]
        return out,check
    vals=[]
    for tag,cfg in CONFIG.items():
        for new in [0,1]:
            a,check=block(tag,new,1,1)
            b,_=block(tag,new,-1,1)
            def moment(A):
                return A[:,1:n+1,0]@np.sqrt(t1)
            def read(Q):
                return (np.trace(Q,axis1=1,axis2=2).real,moment(Q).real,moment(Q).imag)[cfg['branch']]
            fit=read(a)+cfg['bias']*read(b)
            gamma=.5*(np.arctan2(fit[2],fit[1])%(2*np.pi))
            if mode=='exact':assert np.linalg.norm(fit[1:])>1e-12*max(abs(fit))
            vec=np.array([1,np.cos(2*gamma),np.sin(2*gamma)])
            def state(Q):
                out=np.einsum('i,ijk->jk',vec,Q)
                Z=out.trace().real
                assert Z>0
                if mode=='exact':assert np.linalg.eigvalsh(out/Z)[0]>-1e-10
                return Z/.48**cfg['old'][16],out/Z
            f,first=state(a);g,second=state(b)
            delta=first-second
            D=sum(abs(np.linalg.eigvalsh(delta)))/2
            delta[0,1:]=0;delta[1:,0]=0
            D0=sum(abs(np.linalg.eigvalsh(delta)))/2
            c=np.sqrt(t1)@first[1:n+1,0]
            res=np.array([f,g,D,D0,D-D0,c.real,c.imag,gamma])
            if detail and not new:
                print('check',tag,*check,vec@check/(f*.48**cfg['old'][16]))
            if detail:print(tag,new,*(f'{x:.14g}' for x in res))
            vals.append(res)
            if new:
                if detail:print(tag,'delta',*(f'{x:.14g}' for x in res-vals[-2]))
                vals.append(res-vals[-2])
    return np.array(vals).reshape(-1,3,8)
""" +s[s.index('def physical():'):s.index("if __name__ == '__main__':")]
s+="""
if __name__=='__main__':
    physical()
    g=local()
    coarse=solve(g,20,10,72)
    fine=solve(g,32,14,120,detail=True)
    print('absolute error',np.max(abs(coarse-fine)))
    assert np.max(abs(coarse-fine))<1e-7
"""
Path('design/fourier.py').write_text(s)

