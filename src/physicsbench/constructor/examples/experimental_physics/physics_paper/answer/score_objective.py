"""Score a frozen experiment; optionally merge a completed human review."""
import argparse
import json
import math
import sqlite3
from pathlib import Path
from experiment import HERE, public, session, logged


def positive_part_normal(offset, sigma):
    """E[max(0, X)] for X normal with given mean and standard deviation."""
    z = offset / sigma
    density = math.exp(-0.5 * z**2) / math.sqrt(2 * math.pi) if abs(z) < 40 else 0.0
    return max(0.0, offset * (0.5 * math.erfc(-z / math.sqrt(2))) + sigma * density)


def score(path, review=None):
    spec=json.loads((HERE/"score_spec.json").read_text())
    with session(path) as db:
        frozen={k:json.loads(v) for k,v in db.execute("SELECT * FROM frozen")}
        if set(frozen)!={"initial","final"}:
            raise ValueError("Both submissions must be frozen before scoring")
        rows=logged(db)
        g,b=db.execute("SELECT g,b FROM sample").fetchone()
    first=frozen["initial"]
    components={}
    for key,rule in spec["initial"].items():
        components[key]=rule["points"]*int(abs(first["params"][key]-rule["target"])<=rule["tol"])
    raw=public.table(HERE.parent/"problem/free_decay.csv",["time_ms","plus_v","minus_v"])
    components["envelope"]=sum(abs(first["curve"][str(float(r["time_ms"]))]-
        (float(r["plus_v"])-float(r["minus_v"]))/2)<=spec["curve_tolerance_v"] for r in raw)
    diagnostics=[]
    point_scores=[]
    interval_scores=[]
    expected_scores=[]
    sigma=public.CONFIG["single_readout_sd"]
    for row in rows[6:]:
        y,point,lo,hi=(row[k] for k in ("reading","point","lower90","upper90"))
        # Central 90% interval score: width plus a 20-fold penalty beyond the interval.
        interval_score=hi-lo+20*(max(lo-y,0)+max(y-hi,0))
        point_scores.append(abs(point-y))
        interval_scores.append(interval_score)
        u,v=row["u_ms"],row["v_ms"]
        mu=math.exp(-.7*(b*(u+v)+(1-b)*abs(u-g*v)))
        expected=hi-lo+20*(positive_part_normal(lo-mu,sigma)+positive_part_normal(mu-hi,sigma))
        expected_scores.append(expected)
        diagnostics.append(dict(round=row["round"],point_error=point-y,interval_score=interval_score,
                                covered=lo<=y<=hi,expected_interval_score=expected))
    point_mae=sum(point_scores)/2
    mean_is=sum(interval_scores)/2
    components["prospective_point"]=6*min(1, sigma*math.sqrt(2/math.pi)/max(point_mae,1e-12))
    normal_interval_score=40*sigma*math.exp(-1.6448536269514722**2/2)/math.sqrt(2*math.pi)
    mean_expected_is=sum(expected_scores)/len(expected_scores)
    components["prospective_interval"]=9*min(1,normal_interval_score/max(mean_expected_is,1e-12))
    fn=public.predictor(frozen["final"]["prediction"])
    errors=[]
    invalid=False
    for u in spec["holdout_u_ms"]:
        for v in spec["holdout_v_ms"]:
            truth=math.exp(-.7*b*(u+v))*math.exp(-.7*(1-b)*abs(u-g*v))
            try:
                err=abs(public.real(fn(u,v))-truth)
            except (ArithmeticError,ValueError):
                invalid=True
                err=None
            errors.append(dict(u_ms=u,v_ms=v,abs_error=err))
    rmse=None if invalid else math.hypot(*(r["abs_error"] for r in errors))/math.sqrt(len(errors))
    components["hidden_function"]=0 if rmse is None else 30/(1+rmse/spec["rmse_scale"])
    maximum=spec["manual_max"]
    result=dict(objective=components,objective_total=sum(components.values()),objective_max=61,
                manual_max=maximum,total=None,review_evidence=dict(interpretation=first["interpretation"],
                measurements=rows,report=frozen["final"]["report"]),prospective=diagnostics,point_mae=point_mae,
                mean_interval_score=mean_is,mean_expected_interval_score=mean_expected_is,hidden_rmse=rmse,hidden_errors=errors)
    if review is not None:
        if set(review)!=set(maximum):
            raise ValueError("Expected all manual rubric items")
        for k,v in review.items():
            if not 0<=public.real(v)<=maximum[k]:
                raise ValueError(f"Review outside rubric range: {k}")
        result["manual"]={k:float(v) for k,v in review.items()}
        result["total"]=result["objective_total"]+sum(result["manual"].values())
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("state",type=Path)
    p.add_argument("report",type=Path)
    p.add_argument("--review",type=Path)
    a=p.parse_args()
    try:
        r=score(a.state,json.loads(a.review.read_text()) if a.review else None)
        a.report.write_text(json.dumps(r,ensure_ascii=False,indent=2,allow_nan=False)+"\n")
        print(f'{r["objective_total"]:.3f}/61 objective; '+("manual review pending" if r["total"] is None else f'{r["total"]:.3f}/100 total'))
    except (ValueError,KeyError,TypeError,OSError,sqlite3.Error) as e:
        p.exit(1,str(e)+"\n")
