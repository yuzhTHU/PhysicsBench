"""Verify the public Haldane phase map, matrix checks, gaps and signed valley fluxes."""
import argparse
from pathlib import Path

import numpy as np
from scipy.optimize import differential_evolution
from scipy.special import roots_legendre

BONDS = np.array([[0.,1.],[np.sqrt(3)/2,-.5],[-np.sqrt(3)/2,-.5]])
NEXT = np.roll(BONDS,-1,axis=0)-np.roll(BONDS,-2,axis=0)
RECIP = 2*np.pi*np.linalg.inv(np.array([NEXT[0],-NEXT[1]])).T
VALLEY = np.array([-4*np.pi/(3*np.sqrt(3)),0.])


def components(k,a,t1,t2,phi,m):
    ka,kb = k@(a*BONDS).T,k@(a*NEXT).T
    vec = np.stack([t1*np.cos(ka).sum(-1),t1*np.sin(ka).sum(-1),
                    m-2*t2*np.sin(phi)*np.sin(kb).sum(-1)],axis=-1)
    return 2*t2*np.cos(phi)*np.cos(kb).sum(-1),vec


def hamiltonian(k,a,t1,t2,phi,m):
    scalar,vec = components(k,a,t1,t2,phi,m)
    result = np.empty(vec.shape[:-1]+(2,2),complex)
    result[...,0,0],result[...,1,1] = scalar+vec[...,2],scalar-vec[...,2]
    result[...,0,1] = vec[...,0]-1j*vec[...,1]
    result[...,1,0] = result[...,0,1].conj()
    return result


def H(kx, ky, a, t1, t2, phi, m):
    return hamiltonian(np.array([kx, ky]), a, t1, t2, phi, m)


def torus_chern(phi,m,n=30):
    frac = np.arange(n)/n
    k = frac[:,None,None]*RECIP[0]+frac[None,:,None]*RECIP[1]
    h = hamiltonian(k,1,1,.1,phi,m)
    # Periodic Bloch basis for the global invariant, including the mesh seam.
    h[...,0,1] *= np.exp(1j*(k@BONDS[0]))
    h[...,1,0] = h[...,0,1].conj()
    u = np.linalg.eigh(h)[1][...,0]
    ux = np.sum(u.conj()*np.roll(u,-1,axis=0),axis=-1)
    uy = np.sum(u.conj()*np.roll(u,-1,axis=1),axis=-1)
    if min(np.min(abs(ux)),np.min(abs(uy)))<1e-12:
        raise ArithmeticError("Ill-defined link")
    loops = ux*np.roll(uy,-1,axis=0)*np.roll(ux,-1,axis=1).conj()*uy.conj()
    c = np.angle(loops).sum()/(2*np.pi)
    if abs(c-round(c))>1e-7:
        raise ArithmeticError("Global flux failed its integer check")
    return round(c)


def valley_grid(points):
    return VALLEY+points[:,None,None]*RECIP[0]+points[None,:,None]*RECIP[1]


def valley_quadrature(m,n,phi=np.pi/2):
    x,w = roots_legendre(n)
    k = valley_grid(x/12)
    _,d = components(k,1,1,.1,phi,m)
    a,b = k@BONDS.T,k@NEXT.T
    deriv = [np.stack([-np.sin(a)@v,np.cos(a)@v,-.2*np.sin(phi)*(np.cos(b)@z)],axis=-1)
             for v,z in zip(BONDS.T,NEXT.T,strict=True)]
    omega = -.5*np.sum(d*np.cross(*deriv),axis=-1)/np.linalg.norm(d,axis=-1)**3
    return np.linalg.det(RECIP)*(w@omega@w)/(144*2*np.pi)


def valley_links(m,n,phi=np.pi/2):
    k = valley_grid(np.linspace(-1/12,1/12,n+1))
    u = np.linalg.eigh(hamiltonian(k,1,1,.1,phi,m))[1][...,0]
    ux = np.sum(u[:-1].conj()*u[1:],axis=-1)
    uy = np.sum(u[:,:-1].conj()*u[:,1:],axis=-1)
    return np.angle(ux[:,:-1]*uy[1:]*ux[:,1:].conj()*uy[:-1].conj()).sum()/(2*np.pi)


def minimum_gap(m,phi=np.pi/2):
    def gap(frac):
        _,vec = components(frac@RECIP,1,1,.1,phi,m)
        return 2*np.linalg.norm(vec)
    numerical = min(differential_evolution(gap,[(-.5,.5)]*2,seed=i,tol=1e-10).fun
                    for i in (10,11,12))
    mass_shift = 3*np.sqrt(3)*.1*np.sin(phi)
    valleys = 2*min(abs(m+mass_shift),abs(m-mass_shift))
    if abs(numerical-valleys)>1e-8:
        raise ArithmeticError("Independent gap checks disagree for public example")
    return numerical


def run(out):
    out.mkdir(parents=True,exist_ok=True)
    matrices = [np.linalg.eigvalsh(hamiltonian(np.array(k),1,1,.1,np.pi/3,.2))
                for k in ((.37,-.41),(0.,0.))]
    np.testing.assert_allclose(matrices,[[-2.54659937,3.01699584],[-2.70665928,3.30665928]],atol=1e-8,rtol=0)
    params = np.linspace(-6,6,25)
    phases = np.linspace(-np.pi,np.pi,25)
    table = []
    for ratio in params:
        row = []
        for phi in phases:
            delta = 3*np.sqrt(3)*np.sin(phi)
            if abs(abs(ratio)-abs(delta))<1e-12:
                valley_energies = np.linalg.eigvalsh(
                    hamiltonian(np.stack([VALLEY,-VALLEY]),1,1,.1,phi,.1*ratio))
                if np.min(valley_energies[:,1]-valley_energies[:,0])>1e-10:
                    raise ArithmeticError("Analytic closure missing from matrix spectrum")
                row.append("gapless")
            else:
                gold = int(np.sign(delta)) if abs(ratio)<abs(delta) else 0
                value = torus_chern(phi,.1*ratio)
                if value!=gold:
                    raise ArithmeticError(f"Sign or resolution error at {ratio}, {phi}")
                row.append(str(value))
        table.append(row)
    with (out/"phase_map.csv").open("w") as f:
        f.write("m_over_t2/phi,"+",".join(map(str,phases))+"\n")
        for ratio,row in zip(params,table,strict=True):
            f.write(str(ratio)+","+",".join(row)+"\n")
    cases = []
    for ratio in (0.,5.10,5.30):
        m = .1*ratio
        coarse,high = [valley_quadrature(m,n) for n in (16,512)]
        links = valley_links(m,128)
        if abs(high-links)>.00002:
            raise ArithmeticError("Independent valley flux checks disagree")
        cases.append([ratio,torus_chern(np.pi/2,m),minimum_gap(m),coarse,high,links])
    np.savetxt(out/"valley_checks.csv",cases,delimiter=",",fmt="%.10g",comments="",
               header="m_over_t2,chern,min_gap,flux_quad16,flux_quad512,flux_links128")

    heldout = []
    for phi, displacement in ((0.8,-.18),(1.23,.24),(-1.35,-.20)):
        ratio = 3*np.sqrt(3)*np.sin(phi)+displacement
        m = .1*ratio
        high = valley_quadrature(m,512,phi)
        links = valley_links(m,128,phi)
        if abs(high-links)>2e-5:
            raise ArithmeticError("Hidden flux validation failed")
        heldout.append([phi,ratio,torus_chern(phi,m),minimum_gap(m,phi),high,links])
    np.savetxt(out/"heldout.csv",heldout,delimiter=",",fmt="%.10g",comments="",
               header="phi,m_over_t2,chern,min_gap,flux_quad512,flux_links128")

    # Both valleys can close the gap. At the same phases also test gapped neighbours.
    with (out/"heldout_phase.csv").open("w") as f:
        f.write("phi,m_over_t2,phase\n")
        for phi, branch in ((.73, 1), (-1.12, -1)):
            shift = 3*np.sqrt(3)*np.sin(phi)
            for offset in (-.24, 0., .24):
                ratio = branch*shift + offset
                levels = np.linalg.eigvalsh(hamiltonian(np.stack([VALLEY, -VALLEY]), 1, 1, .1, phi, .1*ratio))
                gap = np.min(levels[:, 1] - levels[:, 0])
                np.testing.assert_allclose(gap, .2*abs(offset), atol=1e-12)
                label = "gapless"
                if offset:
                    expected = int(np.sign(shift)) if abs(ratio) < abs(shift) else 0
                    if torus_chern(phi, .1*ratio) != expected:
                        raise ArithmeticError("Held-out phase classification disagrees")
                    label = str(expected)
                f.write(f"{phi:.17g},{ratio:.17g},{label}\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
