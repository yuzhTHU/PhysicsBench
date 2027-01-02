"""交卷后核对新增的零耦合判断。自编方程，不调用或执行答卷中的程序。"""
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
    x,wt=roots_legendre(N)
    gap=w/wave(j,w,ri)-1
    limit=np.log1p(2/gap)
    z=1-gap*np.expm1((1+x)*(limit/2))
    wt*=gap*np.exp((1+x)*(limit/2))*(limit/2)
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
for i,j,lo,hi in [(1,3,1.7,2.4),(1,4,2.1,2.9),(2,4,1.5,2.1)]:
    def match(r):
        def fun(w):
            return wave(i,w,r)+wave(j,w,r)-wave(i,2*w,r)
        return optimize.brentq(fun,lo,hi)
    def coeff(r,n=200):
        return projection(i,j,match(r),n,r)
    for ri in [5.,10.]:
        print('edge',i,j,ri,match(ri),coeff(ri,120),coeff(ri,360),flush=True)
    if coeff(5)*coeff(10)<0:
        rr=optimize.brentq(coeff,5,10,xtol=1e-8)
        print('root',i,j,rr,match(rr),coeff(rr,360),flush=True)

# 进一步核对同一规范下原式与从双线性平流重建的式子。
def units(ri,om,i,j):
    from scipy.special import roots_legendre
    z,wt=roots_legendre(480)
    def mode(h,w):
        k=wave(h,w,ri);d=w/k-z
        def ode(x,y):return [y[1],(k*k-ri/(w/k-x)**2)*y[0]]
        f=integrate.solve_ivp(ode,[-1,1],[0,(-1)**(h-1)],dense_output=True,method='DOP853',rtol=2e-12,atol=1e-14)
        p,u=f.sol(z);norm=np.sqrt(2*ri*(wt@((p/d)**2)))
        return k,d,u/norm,p/d/norm,(u+p/d)/d/norm
    a,b=mode(i,om),mode(j,om)
    K,D,U,V,_=mode(i,2*om)
    def term(x,y,bilinear):
        k,d,u,p,dp=x;l,e,v,q,dq=y
        adv=p*dq if bilinear else dp
        return (-l*u*q+k*d*adv)*(1/e+1/D)+k*d*p*q/e**2
    return [wt@(V*(term(a,b,t)+term(b,a,t)))/(2*(wt@(V*V/D))) for t in [False,True]]
for ri in [5,10]:
    for i,j in [(1,2),(1,3)]:
        om=optimize.brentq(lambda w:wave(i,w,ri)+wave(j,w,ri)-wave(i,2*w,ri),1,2.5)
        print('expression',ri,i,j,om,units(ri,om,i,j))
