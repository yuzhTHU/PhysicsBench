"""仅从论文物理输入建立独立交叉检查。无需模型、不读取或执行作答代码。"""
import numpy as np, math, itertools
from scipy import integrate, optimize
from functools import lru_cache
# Q01。对数距离变换后解边值问题，按连续 Prüfer 相位数零点。
@lru_cache(None)
def wave(j,omega,Ri=5):
    mu=np.sqrt(Ri-.25)
    def det(h):
        p=omega*(1+math.tanh(h))
        def rhs(z,y):return [mu-p*p*math.exp(-2*z)*math.sin(y[0])**2/mu]
        return integrate.solve_ivp(rhs,[0,2*h],[0],method='DOP853',rtol=2e-11,atol=1e-12).y[0,-1]-j*math.pi
    return omega*math.tanh(optimize.brentq(det,.001,j*math.pi/(2*mu)+4))
def projection(i,j,w,N,ri=5):
    # w 是频率，v 是竖向速度。涡量为 ∂x v - ∂z u，保留两种排列。
    from scipy.special import roots_legendre
    z,wt=roots_legendre(N)
    def mode(h,om):
        k=wave(h,om,ri);c=om/k
        def ode(x,y):return [y[1],(k*k-ri/(c-x)**2)*y[0]]
        out=integrate.solve_ivp(ode,[-1,1],[0,1],dense_output=True,method='DOP853',rtol=2e-12,atol=1e-14)
        v,d=out.sol(z)
        scale=np.sqrt(wt@(v*v))
        return k,om-k*z,v/scale,d/scale
    p=mode(i,w);q=mode(j,w)
    K,D,V,_=mode(i,2*w)
    def forcing(a,b):
        k,d,v,y=a
        l,e,u,x=b
        # 去掉各项共有的 i
        fb=ri*(-l/k*y*u/e+v*(x/e+l*u/e**2))
        fv=ri*(l*l/k*y*u/e**2-l*v*(x/e**2+2*l*u/e**3))
        return (K/D)**2*fb-K/D*fv
    force=forcing(p,q)+forcing(q,p)
    return (wt@(V*force))/np.sqrt(wt@(force**2))
for i,j,a,b in [(1,2,1.3,1.36),(2,3,1.14,1.2)]:
    def delta(w):return wave(i,w)+wave(j,w)-wave(i,2*w)
    w=optimize.brentq(delta,a,b)
    print('Q01 projection',i,j,projection(i,j,w,240),projection(i,j,w,480))
    print('Q01',i,j,w,wave(i,w),wave(j,w),wave(i,2*w),delta(w))
print('Q01 near',2*wave(1,.01,10)-wave(1,.02,10))
# Q02。构造单频集体发射矩阵，比较二阶迹判据。
for h in [0,.20008]:
    k=np.arccos((2+2*h-np.sqrt(4+h*h))/2)
    pos=np.arange(3)*8
    K=np.cos(k*(pos[None,:]-pos[:,None]))
    print('Q02',h,'k',k,'trace ratio',np.trace(K@K)/np.trace(K))

# Q04。有限外边界匹配的反射与表面吸收。独立检查通量守恒和高频极限。
from scipy.special import lambertw
def barrier(om,rho,right):
    delta=1e-7
    left=2*(1+delta+np.log(delta))
    def ode(x,y):
        r=2*(1+lambertw(np.exp(x/2-1)).real)
        pot=(1-2/r)*(6/r**2-6/r**3)
        return [y[1],(pot-om*om)*y[0]]
    u,d=integrate.solve_ivp(ode,[left,right],[1.+rho+0j,-1j*om*(1-rho)],method='DOP853',rtol=1e-11,atol=1e-12).y[:,-1]
    a,b=(u-d/(1j*om))/2,(u+d/(1j*om))/2
    return 1-abs(b/a)**2,(1-rho*rho)/abs(a)**2
for m in [.0894,.012,7.086e-6]:print('Q04 exp',m,np.exp(100*m))
for rho in [0,.8,1]:
    for om in [.3,2.]:print('Q04',rho,om,barrier(om,rho,100),barrier(om,rho,200))

# Q03。以单、双激发扇区的无跳跃稳态递推计算散射。归一化取入射振幅的相应阶系数。
def scatter(theta,deltas):
    idx=np.arange(len(deltas));r=np.exp(1j*theta*idx)/np.sqrt(2)
    h=np.diag(deltas)-.5j*np.exp(1j*theta*abs(idx[:,None]-idx[None,:]))
    one=np.linalg.solve(h,-r)
    pairs=list(itertools.combinations(idx,2))
    two=np.zeros((len(idx),len(idx)),complex)
    if pairs:
        A=np.array([[h[i,m]*(j==n)+h[i,n]*(j==m)+h[j,m]*(i==n)+h[j,n]*(i==m) for m,n in pairs] for i,j in pairs])
        b=np.array([r[i]*one[j]+r[j]*one[i] for i,j in pairs])
        for (i,j),val in zip(pairs,np.linalg.solve(A,-b)):two[i,j]=two[j,i]=val
    out=[]
    for u,v in ((1,r.conj()),(0,r)):
        flux=abs(u-1j*(v@one))**2
        g=abs(u*u-2j*u*(v@one)-v@two@v)**2/flux**2 if flux>1e-20 else None
        out.extend([float(flux),None if g is None else float(g)])
    return out
for p,d in [(0,[1]),(.04*np.pi,[.14813419,-.05525395,.14476298]),(np.pi/4,[1e4,2e4])]:
    print('Q03 T gT R gR',scatter(p,d))
for n in [720,1440]:
    x=(np.arange(n)+.23)*2*np.pi/n
    print('Q03 angular',n,np.mean([scatter(0,[np.cos(t),np.sin(t)])[3]<1 for t in x]))
# Q05。零模占据的独立极限检查。H 的耦合块从偶格到奇格。
for size in [24,48]:
    eye=np.eye(size)
    def spectrum(g0,g2):
        b=g0*eye-np.diag(np.ones(size-1),1)+g2*np.diag(np.ones(size-2),2)
        return np.linalg.eigh(1j*np.block([[0*eye,b],[-b.T,0*eye]]))
    for g0 in [0,.1]:
        z,u=spectrum(g0,1-g0)
        v=spectrum(g0,(1-g0)*.8)[1]
        print('Q05 sudden',size,g0,'gap',z[size+1], 'n',np.linalg.norm(u[:,size-1:size+1].conj().T@v[:,:size-1])**2)

# Q06。不从倍频反推对称性。直接计算外通道半周期平移残差，用峰间隔估计周期。
from scipy.signal import find_peaks
def trimer(alpha,tol):
    def fun(z,a):
        b=(alpha+.2j)
        f=(-1.5+1j*abs(a)**2)*a
        f[0]+=b*a[1];f[1]+=b*(a[0]+a[2]);f[2]+=b*a[1]
        return f
    out=integrate.solve_ivp(fun,[0,300],[1.+0j,.2+.1j,0j],method='DOP853',rtol=tol,atol=tol*.001,dense_output=True)
    t=np.arange(150,290,.004)
    P=abs(out.sol(t))**2
    F=abs(np.fft.rfft((P-P.mean(axis=1)[:,None])*np.hanning(t.size)))[:,1:]
    k=(F.argmax(axis=-1)+1)*(2*np.pi/140)
    peaks=find_peaks(P[0],distance=.75*(2*np.pi/k[0])/.004)[0]
    period=(t[peaks[-1]]-t[peaks[0]])/(len(peaks)-1)
    # 峰数受窗口切入点影响。再用整周期自相关极小化校正。
    sl=t[::32]
    assert t[-1]+1.15*period<out.t[-1]
    def err(h):return np.mean((P[0,::32]-abs(out.sol(sl+h)[0])**2)**2)
    period=optimize.minimize_scalar(err,bounds=(period*.9,period*1.1),method='bounded',options={'xatol':1e-8}).x
    residual=np.sqrt(np.mean((P[0]-abs(out.sol(t+period/2)[2])**2)**2))/P[0].std()
    return k,period,residual
for a in [2.33,2.41,2.44]:
    for eps in [1e-8,1e-10]:print('Q06',a,eps,*trimer(a,eps))
