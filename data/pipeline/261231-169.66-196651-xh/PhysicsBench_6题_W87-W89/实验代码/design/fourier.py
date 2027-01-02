"""Run with Python 3, NumPy and SciPy. Both sets of observables use the same states."""
import numpy as np
from math import gcd
CONFIG = {}
import scipy.sparse as sp
from scipy.special import airy, roots_legendre
from itertools import combinations
from functools import lru_cache

d, s, width = 1.5, -1j, .72
# Matrices have incoming rows, outgoing columns. Indices U,W,D,V.
def folded(w):
    r = w/(d*w-1)
    a = d*r*r*(1-d*w+w*w)
    X = np.zeros((2,2,4,4), complex)
    X[1,1] = [[r,0,0,0],[0,w*r,0,1/w],[0,0,w,0],[0,0,0,1]]
    X[1,0,0] = [0,a,0,1]
    X[1,0,1,2] = 1
    X[0,0] = np.diag([w,w*r,r,1])
    X[0,1,1,0] = 1
    X[0,1,2] = [0,a,0,1/(d*w-1)]
    return X

# Independent row construction with two ordinary six-vertex lines.
def six(a,b,e):
    x = np.diag(np.array([a,b,b,a],complex))
    x[1,2], x[2,1] = 1,e
    return x.reshape(2,2,2,2).transpose(1,3,0,2)

def stack(X,Y):
    return np.einsum('ijab,jkce->ikacbe',X,Y).reshape(2,2,len(X[0,0])*len(Y[0,0]),-1)

def pair(w):
    r = w/(d*w-1)
    return stack(six(w,1,1+w*w-d*w), six(1,r,1+r*r-d*r))

# Differentiate folded row by Cauchy extraction. Test pair row by real differences.
@lru_cache(None)
def layers(m,q,other):
    row = pair if other else folded
    X = np.eye(2)[:,:,None,None]
    for i in range(m+q):
        Y = row(s)
        if i == 1 and m == 2:
            if other:
                eps = 1.e-5
                Z = (row(s+eps)-row(s-eps))/(2*eps)
            else:
                circle = .125*np.exp(2j*np.pi*np.arange(32)/32)
                Z = sum(row(s+b)/b for b in circle)/len(circle)
                Z[abs(Z)<1.e-13] = 0
            Y = np.kron(np.eye(2),Y) + np.kron([[0,1],[0,0]],Z)
        X = stack(X,Y)
    # Divide out D propagation. Both nonzero physical outputs are retained.
    Y = [[sp.csr_matrix(x*s**(-q)) for x in xx] for xx in X]
    target = 0
    for i in range(m+q):
        deriv = i == 1 and m == 2
        target = target*(8 if deriv else 4) + (4 if deriv else 0) + (
            (1 if i<m else 3) if other else (3 if i<m else 2))
    factor = 1
    if other:
        # Terminal V projects to -r/w. An isolated D fills with 1+w^2-dw,
        # compared with -1 in folded. Lower Taylor orders vanish at confluence.
        factor = (-1/(d*s-1))**(m+q) * (-(1+s*s-d*s))**q
    return Y,target,factor

def overlap(bra,ket,other=False,cuts=(48,80,120)):
    X,i,c = layers(*bra[:2],other)
    Y,j,e = layers(*ket[:2],other)
    R = sp.csr_matrix(([1.+0j],([0],[0])),shape=(X[1][0].shape[0],Y[1][0].shape[0]))
    XT = [[u.conj().T.tocsr() for u in z] for z in X]
    values = []
    for k in range(max(cuts)):
        xb,yk = XT[int(k not in bra[2])],Y[int(k not in ket[2])]
        R = xb[0]@R@yk[0] + xb[1]@R@yk[1]
        if k+1 in cuts:
            values.append(R[i,j]*np.conj(c)*e)
    return np.array(values)

def local():
    states = [(1,2,0),(2,1,0),(0,2,0),(1,1,0)]
    states += [(m,q,h) for h in (1,2) for m,q in ((0,2),(1,1))]
    # 0 flags unpunctured input, translated to -1 for physical sites.
    def label(b):
        return '%d%d'%b[:2]+('(%d)'%b[2] if b[2] else '')
    J = {label(b):(*b[:2], (b[2],) if b[2] else ()) for b in states}
    J.update({'20t':(2,0,(1,2,4)), '11d':(1,1,(1,3))})
    G = {}
    print('boundary Gram (bra, ket) at 120')
    errs = np.zeros(3)
    for key,a in J.items():
        for goal in [key]+({'20t':['12','02(1)','02(2)','11d'],'11d':['12','02(1)','02(2)'],'02':['21'],'02(1)':['12','02(2)'],'02(2)':['12'],
                             '11(1)':['21','02','11(2)'],'11(2)':['21','02']}.get(key,[])):
            b = J[goal]
            x,y,z = overlap(a,b)
            test, = overlap(a,b,True,(96,))
            errs = np.maximum(errs,abs(np.array([x-z,y-z,test-z])))
            G[key,goal],G[goal,key] = z,z.conjugate()
            if False:print('%5s %5s  %.12g %+.12gi'%(key,goal,z.real,z.imag))
    print('max |difference| 48,80,pair96 vs 120:',*('%.3g'%x for x in errs))
    assert max(errs[1:]) < 1.e-7
    return G

def rule(n,a,b):
    x,w = roots_legendre(n)
    return (a+b+(b-a)*x)/2,w*((b-a)/2)

def columns(u,n):
    shifts,t = rule(n,.85,1.55)
    P = airy(u[:,None]+np.array([0,.48,1.2,1.92]))
    return np.column_stack((P[0],P[1],airy(u[:,None]+shifts)[0]@t))

# Remote offsets by Fourier samples. Modes are taken modulo size.
def solve(G,n,end,size,detail=False,mode='exact'):
    y,t = rule(n,-3,-1)
    u1,t1 = rule(n,-.25,.75)
    u2,t2 = rule(n,.75,end)
    weights = np.r_[t1,t2]
    u=np.r_[u1,u2]
    X=columns(u,n)
    pairs=list(combinations(range(X.shape[1]),2))
    def metric_data(h,alpha,beta,legs):
        def grid(l,r,f):
            u,w=rule(n,l,r)
            P=columns(u,n)
            W=P.T*(w*np.exp(1j*f*(u+2)))
            return P.T@(w[:,None]*P),W@P,W@columns(l+r-u,n)
        A,M,J=grid(h,-1,alpha)
        B,N,K=grid(-3,h,beta)
        D=np.zeros((81,len(pairs)))
        for c,(i,j) in enumerate(pairs):
            D[9*i+j,c]=1
            D[9*j+i,c]=-1
        if 'y' not in legs:J=M
        if 'z' not in legs:K=N
        R=np.kron(A,B)
        return D,D.T@R@D,D.T@np.kron(M,N),D.T@np.kron(J,K),A,B
    def wedge(i,j):
        return np.eye(len(pairs))[pairs.index((min(i,j),max(i,j)))]*np.sign(j-i)
    def tri(i,j,k):
        return X[:,i,None]*wedge(j,k)-X[:,j,None]*wedge(i,k)+X[:,k,None]*wedge(i,j)
    v = np.exp(2j*np.pi*np.arange(size)/size)
    S = -(1-d*v+s*v)/(1-d*s+s*v)
    R = (-s*v)*(v-s)/(1-d*s+s*v)*(1-(s+v)/d)
    assert np.max(abs(abs(S)-1)) < 1.e-13
    A,N,B,H = 1,2,3,8
    spots = (A,N,B)
    knots = dict(zip(spots,(1,-2,1)))
    base = -(1-2*s/d)/(d*width)*sum(b*tri(0,j,j+4) for j,b in knots.items())

    if mode=='free_exchange': S=-np.ones_like(S)
    def block(tag,new,m,spin):


        phi,kap,aa,bb,cc,ee,xr,xi,mr,mi,nr,ni,split,alpha,beta,copies,rev,q0,q1=CONFIG[tag]['old'][1:]
        cfg=CONFIG[tag]
        phi+=new*cfg['delta']
        h,coef=1,1
        sx,sy,c,e=[m*k for k in (aa,bb,cc,ee)]
        xi,mu,nu=complex(xr,xi),complex(mr,mi),complex(nr,ni)
        Dprod,gram,Ta,Tb,Gy,Gz=metric_data(split,alpha,beta,cfg['legs'])
        if mode=='wrong_y_shift':c,e=-c,-e
        if mode=='drop_B_move':e=0
        double=base.copy()
        upper={}
        for j,b in knots.items():
            row = [('21',1j*b/width*tri(0,4,j),(R,))]
            if j in (A,B):
                sig = -1 if j==A else 1
                eta = -sig*kap
                phase = np.exp(1j*sig*phi)
                E = (1-1j*v)*(S if j==A else 1)*(1j*v)**(sx if j==A else sy)
                row.append(('21',1j*phase*tri(0,4,H),(E,)))
                double+=phase*sig*(tri(0,4+j,H)+1j*eta*tri(0,j,H))
            upper[j,] = row
        jj,kk,sig,omega,delta=(B,N,1,-.73+.58j,.78) if rev else (A,B,-1,.81-.52j,-.61)
        if mode!='drop_pulse_single':
            E=(1-1j*v)*(S if jj<kk else 1)*(1j*v)**(-m)
            upper[jj,].append(('21',1j*omega*tri(0,4,kk),(E,)))
        if mode!='drop_pulse_double':
            double+=sig*omega*(tri(0,jj+4,kk)+1j*delta*tri(0,jj,kk))
        upper[()]=[('12',double,())]
        lower = {}
        def add(group,label,coef,dr=False):
            for q in (1,2):
                if q==1 and mode=='drop_lower_single': continue
                if q==1 and mode=='drop_far_single' and not label: continue
                for used in combinations(group,q):
                    rem = tuple(j for j in group if j not in used)
                    waves = tuple(S**sum(k>j for k in used)*((1j*v)**{A:c,N:(m if rev else 0),B:e}[j] if dr else 1) for j in rem)
                    amp = -wedge(0,*used) if q==1 else wedge(*used)
                    lower.setdefault(rem,[]).append((('11' if q==1 else '02')+label,
                                                     coef*amp,waves))
        if h:
            add((A,B),'(%d)'%h,1)
        add(spots,'',.5j)
        add(spots,'',-.5j,True)
        if mode!='drop_second':
            add((A,B),'(2)',xi)
        if mode!='drop_triple':
            lower[()].append(('20t',-1j*mu*wedge(0,4),()))
        if mode not in ('drop_double','drop_lower_single'):
            lower[()].append(('11d',-nu*wedge(0,N),()))
        def terms(left,right):
            total = 0j
            for key,recs in left.items():
                for a,x,w in recs:
                    for b,z,r in right.get(key,[]):
                        if mode=='no_single_mix' and (a.startswith('11(') or b.startswith('11(')) and a!=b:continue
                        factor = G[a,b]
                        for f,g in zip(w,r):
                            factor *= np.vdot(f,g)/size
                        yield factor,np.atleast_2d(z),np.atleast_2d(x)
        Ared=sum(factor*z.T@(ws[:,None]*x.conj()) for basis,ws in ((lower,np.ones(1)),(upper,weights)) for factor,z,x in terms(basis,basis))
        z0=np.trace(gram@Ared).real
        Aprod=Dprod@Ared@Dprod.T
        q=q1 if new else q0
        k=cfg['order']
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
def physical():
    # Compare vacuum removal of 2 and 3 particles with direct spin evolution.
    # The two target configurations differ by the rightmost particle.
    from scipy.sparse.linalg import expm_multiply
    from itertools import permutations
    time = .43
    amp, exact, err = [], [], []
    for n in (2,3):
        holes = (0,2) if n==2 else (0,1,2)
        final = (1,0) if n==2 else (2,1,0)
        states = list(combinations(range(-14,14),n))
        idx = {x:i for i,x in enumerate(states)}
        H = sp.dok_matrix((len(idx),len(idx)))
        for x,j in idx.items():
            H[j,j] = -2*d*sum(i-1 not in x for i in x)
            for i in x:
                for k in (i-1,i+1):
                    if -14<=k<14 and k not in x:
                        H[idx[tuple(sorted(set(x)-{i}|{k}))],j] = 2
        init = np.zeros(len(idx))
        init[idx[tuple(-i for i in reversed(holes))]] = 1
        exact.append(expm_multiply(-1j*time*H.tocsr(),init)[idx[final[::-1]]])
        grid = .33*np.exp(2j*np.pi*np.arange(52)/52)
        w = np.meshgrid(*([grid]*n),indexing='ij')
        wave = np.zeros_like(w[0])
        for perm in permutations(range(n)):
            term = np.prod([w[i]**b for i,b in zip(perm,holes)],axis=0)
            for j,i in combinations(perm,2):
                if j>i:
                    term *= -(1-d*w[j]+w[i]*w[j])/(1-d*w[i]+w[i]*w[j])
            wave += term
        # Check static ordering of the folded product against the coordinate wave.
        sample = (3,10,19)[:n]
        X = np.eye(2)[:,:,None,None]
        for g in sample:
            X = stack(X,folded(grid[g]))
        row = np.eye(len(X[0,0]))[0]
        for j in range(150):
            row = row@X[int(j in holes),0]
        err.append(abs(row[-1]-wave[sample]))
        for z,x in zip(w,final):
            wave *= z**x*np.exp(-2j*time*(z+1/z-d))
        amp.append(wave.mean())
    ederr = abs(amp[1]*amp[0].conjugate()-exact[1]*exact[0].conjugate())
    # Direct propagation across two nearby holes, including adjacent ones.
    w,v = .12-.93j,.04-.85j
    one,two = folded(w),stack(folded(w),folded(v))
    for a,k in ((0,1),(0,2),(1,3),(1,7)):
        f = np.eye(4)[2]
        b = np.eye(16)[10]
        for j in range(115):
            bit = int(j not in (a,k))
            f = f@(one[bit,1]+v**j*one[bit,0])
            b = b@two[bit,1]
        kernel = w**a*v**k-(1-d*v+w*v)/(1-d*w+w*v)*v**a*w**k
        err.extend([abs(f[3]+kernel),abs(b[-1]-kernel)])
    print('direct spin cross error %.3g, local kernels max error %.3g'%(ederr,max(err)))
    assert max(err+[ederr])<1.e-10


if __name__=='__main__':
    physical()
    g=local()
    coarse=solve(g,20,10,72)
    fine=solve(g,32,14,120,detail=True)
    print('absolute error',np.max(abs(coarse-fine)))
    assert np.max(abs(coarse-fine))<1e-7
