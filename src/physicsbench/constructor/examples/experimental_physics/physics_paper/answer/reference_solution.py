"""Replay a complete reference interaction using only readouts for inference."""
import argparse
import csv
import json
import math
from pathlib import Path
from statistics import mean
from experiment import public, initialize, freeze_initial, measure, export_log, finish
from score_objective import score


def write_json(path,obj):
    path.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")


def reduce_free(problem, folder):
    rows=public.table(problem/"free_decay.csv",["time_ms","plus_v","minus_v"])
    t,curve,bg=[],[],[]
    for row in rows:
        a,b=float(row["plus_v"]),float(row["minus_v"])
        t.append(float(row["time_ms"]))
        curve.append((a-b)/2)
        bg.append((a+b)/2)
    logs=[math.log(c) for c in curve]
    rate=-sum((x-mean(t))*(y-mean(logs)) for x,y in zip(t,logs))/sum((x-mean(t))**2 for x in t)
    write_json(folder/"initial.json",dict(background_v=mean(bg),amplitude_v=math.exp(mean(logs)+rate*mean(t)),rate_per_ms=rate))
    with (folder/"envelope.csv").open("w",newline="") as f:
        w=csv.writer(f); w.writerow(["time_ms","signal_v"]); w.writerows(zip(t,curve))
    (folder/"interpretation.md").write_text("半差给出自由演化的指数包络，可据此选择有信号的时间尺度。半和给出近似恒定的电子学背景。自由记录没有脉冲后的延迟维度，不能仅凭拟合确定回波的位置或幅度。\n")
    return rate


def test_strategy(path,folder,rate):
    # Model-informed reference; the realized parameters and future noise are never read.
    grid=[(.5+i*.04,.025+j*.015) for i in range(51) for j in range(18)]
    choices=[(u,v) for u in public.CONFIG["u_ms"] for v in public.CONFIG["v_ms"]]
    forecasts={key:[math.exp(-rate*(b*sum(key)+(1-b)*abs(key[0]-g*key[1]))) for g,b in grid] for key in choices}
    logw=[0.0]*len(grid)
    sigma=public.CONFIG["single_readout_sd"]
    used=set()
    observations=[]
    last_estimate=None

    def normalize():
        top=max(logw)
        weights=[math.exp(x-top) for x in logw]
        total=sum(weights)
        return [w/total for w in weights]

    for n in range(1,9):
        weights=normalize()
        estimate=[sum(w*p[j] for w,p in zip(weights,grid)) for j in range(2)]
        options=[]
        for key,values in forecasts.items():
            if n>6 and key in used:
                continue
            center=sum(w*y for w,y in zip(weights,values))
            variance=sum(w*(y-center)**2 for w,y in zip(weights,values))
            options.append((variance,key,center))
        var,(u,v),center=max(options)
        spread=math.sqrt(var)
        lead="自由包络只能约束总衰减，尚不清楚读出时刻偏离回波峰和不可逆衰减各占多大作用。"
        if observations:
            last=observations[-1]
            lead=f"上轮 ({last['u_ms']},{last['v_ms']}) ms 读数 {last['reading']:.3f}，更新后梯度比估计从 {last_estimate[0]:.2f} 到 {estimate[0]:.2f}，不可逆份额从 {last_estimate[1]:.3f} 到 {estimate[1]:.3f}。"
        reason=lead+f"选择 ({u},{v}) ms，在候选曲线间的幅值标准差为 {spread:.3f}；对比读数与预期均值 {center:.3f} 可进一步区分峰位置和衰减强度。"
        last_estimate=estimate
        action=dict(round=n,u_ms=u,v_ms=v,reason=reason)
        values=forecasts[u,v]
        if n>6:
            # Predict the next noisy reading by inversion of its mixture CDF.
            def quantile(p):
                lo,hi=min(values)-8*sigma,max(values)+8*sigma
                for _ in range(36):
                    mid=(lo+hi)/2
                    mass=sum(w*.5*math.erfc((y-mid)/(sigma*math.sqrt(2))) for w,y in zip(weights,values))
                    if mass<p: lo=mid
                    else: hi=mid
                return (lo+hi)/2
            action.update(point=center,lower90=quantile(.05),upper90=quantile(.95))
        reply=measure(path,action)
        reading=reply["reading"]
        used.add((u,v))
        observations.append(dict(**action,reading=reading,prior=center,spread=spread))
        logw=[w-.5*((reading-y)/sigma)**2 for w,y in zip(logw,values)]
    weights=normalize()
    g=sum(w*p[0] for w,p in zip(weights,grid))
    b=sum(w*p[1] for w,p in zip(weights,grid))
    formula=f"exp(-{rate:.12g}*({b:.12g}*(u+v)+{1-b:.12g}*abs(u-{g:.12g}*v)))"
    write_json(folder/"prediction.json",dict(kind="formula",expression=formula))
    surprising=max(observations,key=lambda x:abs(x["reading"]-x["prior"])/math.hypot(sigma,x["spread"]))
    diagnostic=max(observations[6:],key=lambda x:x["spread"])
    lines=["# 自旋回波测量简报","",
           f"第 {surprising['round']} 轮在 ({surprising['u_ms']},{surprising['v_ms']}) ms 得到 {surprising['reading']:.4f}。此前预测均值为 {surprising['prior']:.4f}；在合并模型分歧和读出噪声后，这是标准化偏差最大的一次。我据此调整了对不同梯度比与失相份额的估计。",""]
    for r in observations[6:]:
        lines.append(f"- 第 {r['round']} 轮 ({r['u_ms']},{r['v_ms']}) ms：事前 {r['point']:.4f}，90% 区间 [{r['lower90']:.4f},{r['upper90']:.4f}]；实测 {r['reading']:.4f}，偏差为 {(r['reading']-r['point'])/sigma:.2f} 个读出标准差。")
    lines.extend(["",f"第 {diagnostic['round']} 轮的候选模型分歧较大（幅值标准差 {diagnostic['spread']:.4f}），相对另一次更有区分力。当前拟合的响应峰位和宽度可用于插值。对未测长延迟的预测依赖选取的模型族；八个带噪幅值不能唯一证明微观失相机制。"])
    (folder/"report.md").write_text("\n".join(lines)+"\n")


def replay(problem,out,seed):
    out.mkdir(parents=True,exist_ok=True)
    path=out/"session.sqlite"
    initialize(path,seed)
    folder=out/"submission";folder.mkdir()
    rate=reduce_free(problem,folder)
    freeze_initial(path,folder)
    test_strategy(path,folder,rate)
    export_log(path,folder/"measurement_log.csv")
    finish(path,folder)
    result=score(path)
    write_json(out/"score.json",result)
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("problem",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--seed",type=int,default=2026)
    a=p.parse_args()
    r=replay(a.problem,a.output,a.seed)
    print(f'{r["objective_total"]:.3f}/61 objective; RMSE {r["hidden_rmse"]:.6f}')
