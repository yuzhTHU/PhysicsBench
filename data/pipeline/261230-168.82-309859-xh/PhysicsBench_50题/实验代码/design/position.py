"""Real QR, lattice translations, and three angular samples of each projector."""
from functools import lru_cache

import numpy as np
from scipy.sparse import csr_matrix
from scipy.special import airy, roots_legendre

CONFIG = {}

s = -1j
d = 1.5
width = .72
norm0 = 2 * width / 3


def vertices(n):
    """Taylor coefficients via a Jordan block, W -> D normalized to one."""
    I = np.eye(n, dtype=complex)
    w = s*I + np.eye(n, k=1)
    c = np.linalg.inv(d*w-I)
    r = w@c
    alpha = d*r@r@(I+w@w-d*w)
    return {(1,'U'): [('U',1,r),('W',0,alpha),('V',0,I)],
            (1,'W'): [('W',1,w@r),('D',0,I),('V',1,np.linalg.inv(w))],
            (1,'D'): [('D',1,w)], (1,'V'): [('V',1,I)],
            (0,'U'): [('U',0,w)], (0,'V'): [('V',0,I)],
            (0,'W'): [('W',0,w@r),('U',1,I)],
            (0,'D'): [('D',0,r),('W',1,alpha),('V',1,c)]}


@lru_cache(None)
def build(m, q):
    sizes = list(range(1,m+1)) + [1]*q
    rows = [vertices(n) for n in sizes]
    start = tuple(('U',0) for n in sizes)
    end = tuple(zip('V'*m+'D'*q, (n-1 for n in sizes)))
    states, index, edges, rev = [start], {start:0}, [[[],[]],[[],[]]], {}
    for j, state in enumerate(states):
        for x in (0,1):
            paths = [((),x,1)]
            for row,(ch,t) in zip(rows,state):
                paths = [(a+((b,u),),y,z*f) for a,spin,z in paths
                         for b,y,M in row[spin,ch] for u,f in enumerate(M[t]) if f]
            for a,y,z in paths:
                if a not in index:
                    index[a] = len(states)
                    states.append(a)
                k = index[a]
                edges[x][y].append((k,j,z))
                rev.setdefault(k,set()).add(j)
    # Only states reachable from start and able to reach end can contribute.
    keep = [index[end]]
    lookup = {keep[0]:0}
    for k in keep:
        for j in sorted(rev.get(k,())):
            if j not in lookup:
                lookup[j] = len(keep)
                keep.append(j)

    def make(e):
        ijz = [(lookup[k], lookup[j], z) for k,j,z in e if k in lookup and j in lookup]
        shape = (len(keep),len(keep))
        if not ijz:
            return csr_matrix(shape, dtype=complex)
        i,j,z = zip(*ijz)
        return csr_matrix((z,(i,j)), shape=shape)
    return [[make(e) for e in row] for row in edges], lookup[0]


@lru_cache(None)
def cross(left, right, length):
    """<left|right> with each state specified as (m,q,tuple of fixed holes)."""
    m,q,h = left
    n,r,k = right
    T,i = build(m,q)
    U,j = build(n,r)
    R = np.zeros((T[1][1].shape[0],U[1][1].shape[0]), complex)
    R[i,j] = 1
    for l in range(length):
        R = sum((B@(A.conjugate()@R).T).T for A,B in zip(T[int(l not in h)],U[int(l not in k)]))
    return R[0,0]*s**((q-r)*length)


def grid(lo,hi,n):
    x,h = roots_legendre(n)
    return lo+(hi-lo)*(1+x)/2, h*(hi-lo)/2



@lru_cache(None)
def orbitals(h, alpha, beta, legs, n, tail):
    """Real QR on each leg separately to preserve the transpose convention."""
    xo,wo = grid(.85,1.55,n)
    loc = [0,1.2-width,1.2,1.2+width]

    def basis(t,wt):
        f = [f for v in loc for f in airy(t+v)[:2]]
        f.append(wo@airy(t+xo[:,None])[0])
        return np.sqrt(wt[:,None])*np.column_stack(f)

    def leg(lo,hi,angle):
        t,w = grid(lo,hi,n)
        F = basis(t,w)
        Q,R = np.linalg.qr(F,mode='reduced')
        U = np.exp(1j*angle*(t+2))
        M = Q.T@(U[:,None]*Q)
        np.testing.assert_allclose(R.T@M@R,F.T@(U[:,None]*F),atol=1.e-14)
        return R,M,Q.T@(U[:,None]*Q[::-1])

    Ry,My,Jy = leg(h,-1,alpha)
    Rz,Mz,Jz = leg(-3,h,beta)
    assert legs in ('y','z','yz')
    # The carrier on each reflected coordinate is compensated before the phase D.
    M = np.kron(My,Mz)
    MJ = np.kron(Jy if 'y' in legs else My, Jz if 'z' in legs else Mz)
    u0,w0 = grid(-.25,.75,n)
    u1,w1 = grid(.75,tail,n)
    V,T = np.linalg.qr(basis(np.r_[u0,u1],np.r_[w0,w1]),mode='reduced')

    def wedge(i,j):
        return np.kron(Ry[:,i],Rz[:,j])-np.kron(Ry[:,j],Rz[:,i])

    def minor(a,b,c):
        return sum(np.outer(wedge(i,j),T[:,k]) for i,j,k in ((a,b,c),(b,c,a),(c,a,b)))

    return wedge,minor,np.sqrt(w0)@V[:n],M,MJ


@lru_cache(None)
def shifts(length):
    # Taylor series in the unshifted residual lattice coordinate.
    r = 1/(d-1j)
    S = 1j*np.r_[r,-d**2*r**(2+np.arange(length-1))]
    num = np.convolve([0,s*s,-s], [1-s/d,-1/d])
    U = np.convolve(num, (-s/(1-d*s))**np.arange(length)/(1-d*s))[:length]
    E = np.zeros(length,complex)
    E[:2] = [1,s]
    EA = np.convolve(S,E)[:length]
    # Phase-sensitive Parseval check, using the rational kernels on |v|=1.
    v = np.exp(2j*np.pi*np.arange(512)/512)
    Sv = -(1-d*v+s*v)/(1-d*s+s*v)
    Uv = -s*v*(v-s)*(1-(s+v)/d)/(1+s*v-d*s)
    np.testing.assert_allclose([np.vdot(U,EA),np.vdot(U,E)],
                               [np.mean(Uv.conj()*t*(1+s*v)) for t in (Sv,1)],
                               rtol=1e-11,atol=1e-12)
    return S,U,EA,E


def move(vec, r):
    """Multiply by (iv)^r, keeping the last slot for index -1."""
    assert r in (-1,1) and np.linalg.norm(vec[-1]) < 1.e-9
    return (1j**r)*np.roll(vec, r)



ANGLES = np.arange(3)*np.pi/3


def insertions(A,M,MJ,r,case,q):
    """Return K/z^(r-1) at three angles. Only one open network per pair ±k."""
    y,b,order = case['py'],case['pz'],case['order']
    assert sorted(y)==sorted(b)==list(range(r)) and 0<=q<order
    z=A.trace().real
    f=(A/z).reshape(9,9,9,9)
    iy,ib=list(range(r)),list(range(r))
    H=np.zeros_like(A)
    for j in range(1,order//2+1):
        iy=[y[a] for a in iy]
        ib=[b[a] for a in ib]
        args=[]
        for a in range(1,r):
            args.extend([f,[a,a+r,iy.index(a),ib.index(a)+r]])
        out=[iy.index(0),ib.index(0)+r,0,r]
        for t in range(2):
            if out[t]==out[t+2]:
                out[t]=2*r+t
                args.extend([np.eye(9),[out[t],out[t+2]]])
        args.append(out)
        B=np.einsum(*args,optimize=('greedy',9**6)).reshape(A.shape)
        if j*2==order:
            np.testing.assert_allclose(B,B.conj().T,atol=2.e-13)
            H+=(-1)**q*B
        else:
            B*=np.exp(-2j*np.pi*j*q/order)
            H+=B+B.conj().T
    # The identity term uses the uncompressed unitary, so its coefficient is exact.
    V=np.cos(ANGLES[:,None,None])*M+1j*np.sin(ANGLES[:,None,None])*MJ
    K=(np.eye(len(M))+V@H@V.conj().transpose(0,2,1))/order
    np.testing.assert_allclose(K,K.conj().transpose(0,2,1),atol=2.e-13)
    assert np.linalg.eigvalsh(K).min()>-1.e-12
    return K


def amplitudes(case,m,n,length,tail,flag):
    tag,phi,kappa,a,b,c,e,xr,xi,mr,mi,nr,ni,h,alpha,beta,r,reverse,q0,q1 = case['old']
    q = (q0,q1)[flag]
    phi += flag*case['delta']
    da,db,dc,de = (m*i for i in (a,b,c,e))
    x,mu,nu = complex(xr,xi),complex(mr,mi),complex(nr,ni)
    wedge,minor,test,M,MJ = orbitals(h,alpha,beta,case['legs'],n,tail)
    S,U,EA,EB = shifts(length)
    J12,J21,J02,J11 = [(i,j,()) for i,j in [(1,2),(2,1),(0,2),(1,1)]]

    # X: first sum within identical residual-center records.
    X1 = np.stack([t/width * U[:,None,None] * minor(0,1,k)
                   for k,t in zip((2,4,6),(1,-2,1))])
    X2 = -(1-2*s/d)/d * sum(t/width*minor(0,k,k+1)
                            for k,t in zip((2,4,6),(1,-2,1)))
    for j,sign,E,offset in [(0,-1,EA,da),(2,1,EB,db)]:
        k = 2+2*j
        t = np.exp(1j*sign*phi)
        X1[j] += t*move(E,offset)[:,None,None]*minor(0,1,8)
        X2 += t*sign*(minor(0,k+1,8)-1j*sign*kappa*minor(0,k,8))
    if reverse:
        # J1=B-m, J2=N. Use physical increasing order in the filled columns.
        c0=-.73+.58j
        X1[2]+=c0*move(EB,-m)[:,None,None]*minor(0,1,4)
        X2-=c0*(minor(0,4,7)+.78j*minor(0,4,6))
    else:
        c0=.81-.52j
        X1[0]+=c0*move(EA,-m)[:,None,None]*minor(0,1,6)
        X2-=c0*(minor(0,3,6)-.61j*minor(0,2,6))
    X1 *= 1j
    # Y: a shifted hole that is absorbed in the window loses its offset phase.
    one = np.zeros(length,complex)
    one[0] = 1
    Y0 = wedge(2,6)
    fixed = np.zeros((3,length,len(Y0)),complex)
    fixed[0] = -np.outer(S,wedge(0,6))
    fixed[2] = -np.outer(one,wedge(0,2))
    diff = np.zeros_like(fixed)
    for j,kernel,offset,orb in [(0,np.convolve(S,S)[:length],dc,wedge(4,6)),
                           (2,one,de,wedge(2,4))]:
        diff[j] = .5j*np.outer(kernel-move(kernel,offset),orb)
    if reverse:diff[1]=.5j*np.outer(S-move(S,m),wedge(2,6))
    # Every two-hole record retains A or B. The two offset states are orthogonal.
    pairs = np.stack([wedge(0,k) for k in (2,4,6)])

    def whiten(spec,record):
        # Embed each coherent sum in orthonormal lattice coordinates. The final
        # two axes index the first window and third window (including vacuum).
        G = np.array([[cross(l,r,length) for r in spec] for l in spec])
        np.testing.assert_allclose(G,G.conj().T,atol=1.e-12)
        vals,V = np.linalg.eigh(G)
        assert vals.min()>-1.e-12*max(vals)
        L = np.sqrt(np.maximum(vals,0))[:,None]*V.conj().T
        np.testing.assert_allclose(L.conj().T@L,G,atol=2.e-13)
        return np.tensordot(L,record,axes=1).reshape(-1,len(M),len(test)+1)

    empty = np.zeros((5,len(M),len(test)+1),complex)
    empty[0,:,1:] = X2
    empty[1:,:,0] = [Y0,x*Y0,-1j*mu*wedge(0,1),-nu*wedge(0,4)]
    Z0 = whiten([J12,(0,2,(1,)),(0,2,(2,)),(2,0,(1,2,4)),(1,1,(1,3))],empty)
    single = np.zeros((4,3,length,len(M),len(test)+1),complex)
    single[0,:,:,:,1:] = X1
    single[1,:,:,:,0] = fixed
    single[2,:,:,:,0] = x*fixed
    single[3,:,:,:,0] = diff
    Z1 = whiten([J21,(1,1,(1,)),(1,1,(2,)),J02],single)
    double = np.zeros((1,3,len(M),len(test)+1),complex)
    double[0,:,:,0] = pairs/np.sqrt(2)
    Z2 = whiten([J11],double)
    Z = np.concatenate([Z0,Z1,Z2])
    mat = Z.transpose(1,0,2).reshape(len(M),-1)
    A = mat@mat.conj().T
    K = insertions(A,M,MJ,r,case,q)
    scale = A.trace().real**(r-1)/norm0**r
    # Contract only the measured scalar before maximizing. The third window
    # remains available for a single full contraction at the common angle.
    F = np.einsum('kij,ji->k',K,A).real*scale
    W = (Z[:,:,1:]@test).T@Z[:,:,0].conj()
    C = np.einsum('kij,ji->k',K,W)*scale
    signal = (F,C.real,C.imag)[case['branch']]

    def conditional(gamma):
        weights = (1+2*np.cos(2*(gamma-ANGLES)))/3
        P = np.tensordot(weights,K,axes=1)
        t = (P@mat).reshape(len(M),-1,len(test)+1).transpose(1,0,2)
        R = t.reshape(-1,len(test)+1).T@Z.reshape(-1,len(test)+1).conj()
        z = np.trace(R).real
        np.testing.assert_allclose(z*scale,weights@F,rtol=2.e-11,atol=1.e-32)
        np.testing.assert_allclose((test@R[1:,0])*scale,weights@C,rtol=2.e-10,
                                   atol=1.e-14*z*scale)
        R /= z
        np.testing.assert_allclose(R,R.conj().T,atol=1.e-12)
        assert z>0 and np.linalg.eigvalsh(R).min()>-1.e-11
        return z*scale,R,test@R[1:,0]
    return signal,conditional


def evaluate(c,n,length,tail):
    rows = []
    for flag in (0,1):
        positive,plus = amplitudes(c,1,n,length,tail,flag)
        negative,minus = amplitudes(c,-1,n,length,tail,flag)
        coeff = np.fft.fft(positive+c['bias']*negative)/3
        gamma = (-np.angle(coeff[1])/2)%np.pi if coeff[1]!=0 else 0.
        if gamma>=np.pi:
            gamma=0.
        f,A,C = plus(gamma)
        g,B,_ = minus(gamma)
        diff = A-B
        D = .5*np.sum(abs(np.linalg.eigvalsh(diff)))
        diff[0,1:] = diff[1:,0] = 0
        D0 = .5*np.sum(abs(np.linalg.eigvalsh(diff)))
        rows.append([f,g,D,D0,D-D0,C.real,C.imag,gamma])
    a,b = np.array(rows)
    return np.stack([a,b,b-a])


if __name__ == '__main__':
    print('case flag F+ F- D D0 G Re(C+) Im(C+) gamma')
    for name,c in CONFIG.items():
        previous = None
        for gridpars in [(24,64,14),(36,96,18)]:
            print('n length tail',*gridpars)
            result = evaluate(c,*gridpars)
            for label,values in zip((0,1,'delta'),result):
                print(name,label,*(f'{x:.14g}' for x in values),flush=True)
            if previous is not None:
                change = np.abs(result-previous)
                print('max absolute change',change.max())
                assert change.max()<1.e-10
            previous = result
