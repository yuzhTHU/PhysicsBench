"""Build the benchmark's semi-discrete inputs, then compare a forward solve with the plotted data."""
import argparse
import json
from pathlib import Path

import numpy as np
from numpy.polynomial import Legendre
from numpy.polynomial.chebyshev import chebder, chebval
from scipy.linalg import block_diag, cholesky, eigh, expm, solve, solve_triangular, svdvals
from scipy.optimize import minimize_scalar
from scipy.special import roots_legendre

LENGTHS = (1.0, 0.2)
NAMES = ("optimal", "mean_lambda1", "mean_lambda0p2")
HERE = Path(__file__).resolve().parent


def gain(P, W, C0):
    """Return ensemble and unrestricted optimal gains in the supplied energy norm."""
    initial = np.trace(W @ C0).real
    mean = np.trace(W @ P @ C0 @ P.conj().T).real / initial
    factor = cholesky(W)
    adjoint = solve_triangular(factor.conj().T, (factor @ P).conj().T, lower=True)
    return float(mean), float(svdvals(adjoint)[0]**2)


def build_pencil(order=32, alpha=0, beta=2):
    """Chebyshev coefficient state (v, i*eta); boundary pencil rows impose decay at rate 200."""
    size = order + 1
    nodes = np.cos(np.pi*np.arange(size)/order)

    def basis(points, derivative=0):
        coeff = chebder(np.eye(size), m=derivative, axis=0)
        return chebval(points, coeff).T

    value, first, second, fourth = [basis(nodes, j) for j in (0,1,2,4)]
    k2 = alpha**2+beta**2
    laplace = second - k2*value
    mass_v = laplace.copy()
    rhs_v = (fourth - 2*k2*second + k2**2*value)/1000
    rhs_eta = laplace/1000
    coupling = -2*beta*nodes[:,None]*value
    if alpha:
        base = (1-nodes**2)[:,None]
        rhs_v = rhs_v - 1j*alpha*(base*laplace + 2*value)
        rhs_eta = rhs_eta - 1j*alpha*base*value
    for i, row in zip((0,1,-2,-1), (value[0],first[0],first[-1],value[-1]), strict=True):
        mass_v[i] = row
        rhs_v[i] = -200*row
    for i in (0,-1):
        rhs_eta[i] = -200*value[i]
        coupling[i] = 0
    mass = block_diag(mass_v,value)
    rhs = np.block([[rhs_v,np.zeros_like(rhs_v)],[coupling,rhs_eta]])
    points, weights = roots_legendre(order+2)
    v, dv = basis(points), basis(points,1)
    gram = v.T @ (weights[:,None]*v)
    energy = block_diag(dv.T@(weights[:,None]*dv)+k2*gram,gram)
    nodal_to_coeff = solve(value,np.eye(size))
    data = dict(A=solve(mass,rhs), W=energy, y=nodes, cheb_values=value)
    for length, field in zip(LENGTHS,("C_lambda1","C_lambda0p2"), strict=True):
        kernel = np.exp(-((nodes[:,None]-nodes)/length)**2)/size
        covariance = nodal_to_coeff @ kernel @ nodal_to_coeff.T
        data[field] = block_diag((covariance+covariance.T)/2,np.zeros_like(covariance))
    return data


def energy_model(data):
    factor = cholesky(data["W"])
    inverse = solve_triangular(factor,np.eye(len(factor)))
    generator = factor @ data["A"] @ inverse
    covs = [factor @ data[name] @ factor.T for name in ("C_lambda1","C_lambda0p2")]
    return generator, [c/np.trace(c) for c in covs]


def tapered_model(order=48, lengths=LENGTHS):
    """Galerkin projection of the wall-compatible benchmark ensemble in energy-normal modes."""
    x, weights = roots_legendre(max(96,3*order))
    polys = [np.sqrt((2*j+1)/2)*Legendre.basis(j) for j in range(order)]
    wall = Legendre([2/3,0,-2/3])  # 1-y^2
    def values(family, k=0):
        return np.stack([p.deriv(k)(x) for p in family],axis=1)
    def gram(u,v):
        return u.T@(weights[:,None]*v)
    vb = [p*wall**2 for p in polys]
    eb = [p*wall for p in polys]
    v,dv,d2v = [values(vb,j) for j in (0,1,2)]
    eta,deta = values(eb),values(eb,1)
    mv = gram(dv,dv)+4*gram(v,v)
    lv = d2v-4*v
    rv, modes_v = eigh(gram(lv,lv),mv)
    re, modes_eta = eigh(gram(deta,deta)+4*gram(eta,eta),gram(eta,eta))
    coupling = modes_eta.T@gram(eta,(-4*x[:,None])*v)@modes_v
    generator = np.block([[np.diag(-rv/1000),np.zeros_like(coupling)],
                          [coupling,np.diag(-re/1000)]])
    projection = (modes_v.T@mv@values(polys).T)*weights
    covs = []
    for length in lengths:
        kernel = np.exp(-((x[:,None]-x)/length)**2)
        c = projection@kernel@projection.T
        covs.append(block_diag(c/np.trace(c),np.zeros_like(c)))
    return generator,covs


def gains(propagator,covs,with_optimal=True):
    gram = propagator.conj().T@propagator
    means = [float(np.sum(gram*c.T).real) for c in covs]
    return [svdvals(propagator)[0]**2,*means] if with_optimal else means


def propagate(generator,covs,times,with_optimal=True):
    step = expm(generator*(times[1]-times[0]))
    propagator = np.eye(len(generator))
    if times[0]!=0 or not np.allclose(np.diff(times),times[1]-times[0]):
        raise ValueError("Expected uniform time grid starting at zero")
    result = []
    for _ in times:
        result.append(gains(propagator,covs,with_optimal))
        propagator = step@propagator
    return np.asarray(result)


def peaks(generator,covs,curves):
    result = []
    for j in range(curves.shape[1]):
        i = int(np.argmax(curves[:,j]))
        def loss(t):
            return -gains(expm(t*generator),covs)[j]
        opt = minimize_scalar(loss,bounds=(max(0,i-1),min(len(curves)-1,i+1)),method="bounded")
        result.append(dict(t=float(opt.x),gain=float(-opt.fun)))
    return result


def write_curves(path,times,data,names):
    np.savetxt(path,np.column_stack([times,data]),delimiter=",",fmt="%.10g",
               header="t,"+",".join(names),comments="")


def run(out):
    np.testing.assert_allclose(gain(np.array([[1., 1.], [0., 1.]]), np.diag([1., 2.]), np.eye(2)),
                               [4/3, 2])
    public,ref = out/"problem",out/"answer"/"reference"
    public.mkdir(parents=True,exist_ok=True)
    ref.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(public/"channel_matrices.npz",**build_pencil())
    with np.load(public/"channel_matrices.npz",allow_pickle=False) as inputs:
        a,covs = energy_model(inputs)
    times = np.arange(301)
    curves = propagate(a,covs,times)
    write_curves(ref/"paper_curves.csv",times,curves,NAMES)
    if not np.allclose(curves[80],gains(expm(80*a),covs),rtol=1e-8):
        raise ArithmeticError("Matrix-exponential check failed")
    stats = {"paper_peaks":peaks(a,covs,curves)}
    for fig in (4,5):
        digit = np.loadtxt(HERE/"reference"/f"figure{fig}_digitized.csv",delimiter=",",skiprows=1)
        fitted = curves[:len(digit)] if fig==4 else propagate(a,covs,digit[:,0],False)
        difference = fitted-digit[:,1:]
        scale = digit[:,1:].max(axis=0)
        stats[f"figure{fig}"] = dict(nrmse=(np.sqrt(np.mean(difference**2,axis=0))/scale).tolist(),
                                     max_abs_error=np.max(abs(difference),axis=0).tolist())
        if np.any(np.sqrt(np.mean(difference**2,axis=0))/scale>0.01):
            raise ArithmeticError(f"Figure {fig} failed the 1% check")
    other = np.loadtxt(HERE/"reference/figure4_other_waves.csv",delimiter=",",skiprows=1)
    right = np.loadtxt(HERE/"reference/figure4_panel_b_optimal.csv",delimiter=",",skiprows=1)
    first = np.loadtxt(HERE/"reference/figure4_digitized.csv",delimiter=",",skiprows=1)
    waves = [(0,2,"a0_b2"),(1,2,"a1_b2"),(.5,2,"a0p5_b2"),(0,1,"a0_b1"),(0,3,"a0_b3")]
    full = []
    column_names = []
    stats["figure4_all_waves"] = {}
    for j,(alpha,beta,label) in enumerate(waves):
        if j==0:
            all_curves,target = curves[:201],first[:,1:]
        else:
            other_a,other_covs = energy_model(build_pencil(32,alpha,beta))
            all_curves = propagate(other_a,other_covs,other[:,0])
            target = other[:,1+3*(j-1):1+3*j]
        # The optimal curve is printed twice; validate each panel against its own path.
        differences = np.column_stack([all_curves-target,all_curves[:,0]-right[:,j+1]])
        scale = np.r_[target.max(axis=0),right[:,j+1].max()]
        nrmse = np.sqrt(np.mean(differences**2,axis=0))/scale
        if max(nrmse)>0.01:
            raise ArithmeticError(f"Figure 4 did not match for {label}")
        stats["figure4_all_waves"][label] = dict(zip((*NAMES,"optimal_panel_b"),nrmse.tolist()))
        full.append(all_curves)
        column_names.extend(label+"_"+name for name in NAMES)
    write_curves(ref/"figure4_all_computed.csv",other[:,0],np.column_stack(full),column_names)
    a,covs = tapered_model()
    variant = propagate(a,covs,times)
    write_curves(ref/"wall_compatible_curves.csv",times,variant,NAMES)
    stats["wall_compatible_peaks"] = peaks(a,covs,variant)
    lengths = (.28,.61)
    hidden_curves = []
    for order in (48,64):
        hidden_a,hidden_c = tapered_model(order,lengths)
        hidden_curves.append(propagate(hidden_a,hidden_c,times,False))
    agreement = np.max(abs(hidden_curves[0]-hidden_curves[1]),axis=0)/hidden_curves[1].max(axis=0)
    if np.max(agreement)>1e-4:
        raise ArithmeticError("Held-out spatial convergence check failed")
    stats["hidden_refinement_error"] = agreement.tolist()
    write_curves(ref/"heldout.csv",times,hidden_curves[1],["mean_lambda0p28","mean_lambda0p61"])
    for values in (curves,variant):
        if not np.allclose(values[0],1) or np.any(values[:,1:]>values[:,:1]+1e-8):
            raise ArithmeticError("Gain inequality or normalization failed")
    (ref/"verification.json").write_text(json.dumps(stats,indent=2,allow_nan=False)+"\n")
    return stats


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path,help="A task directory, or an empty directory for a replay")
    print(json.dumps(run(parser.parse_args().output),indent=2))
