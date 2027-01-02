"""Offline replay against frozen papers, original grades, and non-cached usage."""
from collections import defaultdict
import csv
import json
from pathlib import Path
import statistics as st
import sys
sys.dont_write_bytecode = True
from flow import ARCHIVE, MODES, read, require, slots, marks, fit

ROOT = ARCHIVE.parent
OUT = ROOT/"统计与复核/降耗验证"
LABELS = dict(full="原双评", explore="探索单评", select="170 临界复评", joint="联合条件复评", wide="宽区间复评")


def table(p):
    with p.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))


def write(name, rows):
    with (OUT/name).open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def groups(job, ledger):
    # Each tool call may have several commands, but only one next response.
    calls,commands=[],[]
    events = [json.loads(s) for s in (job/"events.jsonl").read_text().splitlines()]
    require(events[0]["thread_id"]==ledger[0]["会话"],job)
    for event in events:
        if event["type"]!="item.completed":
            continue
        item=event["item"]
        if item["type"]=="command_execution":
            commands.append((item["command"],item["aggregated_output"].strip()))
        if item["type"]=="tool_call":
            calls.append(commands)
            commands=[]
    require(not commands and len(calls)+(events[-1]["type"]=="turn.completed")==len(ledger),job)
    return calls


def trace(p, i, rows):
    q=(p/"public/question.txt").read_text().strip()
    calls=groups(p.parent/"jobs"/f"Solve{i}{p.name}", rows)
    seen=set()
    full=False
    n=identical=tracked=after=before=0
    for pos,commands in enumerate(calls):
        for cmd,s in commands:
            if full and "question.txt" in cmd and s and s in q:
                n+=1
                identical+=int(s in seen)
                if len(commands)==1 and pos+1<len(rows):
                    tracked+=1
                    after+=int(rows[pos+1]["未缓存输入"])
                    before+=int(rows[pos]["输出"])
            seen.add(s)
            full |= q in s
    return dict(题号=str(p.relative_to(ARCHIVE)),档位=["Luna","Sol","6 Astra","6.3 Astra"][i],
                重读=n,与此前某次输出完全相同=identical,可匹配=tracked,下一响应未缓存输入=after,
                发起响应输出=before,差额=after-before)


def header(job, rows):
    calls=groups(job,rows)
    pos=set()
    for marker in ("## 公开题面","# 物理研究解答评阅规则"):
        pos.add(next(j for j,cmds in enumerate(calls) if any(marker in s for cmd,s in cmds)))
    return sum(int(rows[j+1]["未缓存输入"])-int(rows[j]["输出"]) for j in pos)


def items():
    ledger=table(ARCHIVE/"records/响应.csv")+table(ARCHIVE/"records/全程调度与开发.csv")
    require(len({r["response_id"] for r in ledger})==len(ledger)==7279, "ledger")
    total=sum(int(r["未缓存加输出"]) for r in ledger)
    logs=defaultdict(list)
    stages=defaultdict(int)
    for r in ledger:
        stages[r["阶段"]]+=int(r["未缓存加输出"])
        if r["阶段"] in ("作答","双评"):
            logs[r["轮次"],r["角色"]].append(r)
    for v in logs.values():
        v.sort(key=lambda r:r["UTC"])
    costs={k:sum(int(x["未缓存加输出"]) for x in v) for k,v in logs.items()}
    require(total==15492934 and len(costs)==600 and stages["双评"]==6575597,"totals")
    data, inputs, traces, headers = [], [], [], []
    for row in table(ROOT/"50题成绩.csv"):
        name=row["题号"]
        p=ARCHIVE/name
        w,t=p.parent,p.name
        book,skipped,common=slots(p)
        original=read(p/"results.json")
        codes={ig:marks(p,k) for ig,k in book.items()}
        rates={ig:costs[w.name,k] for ig,k in book.items()}
        for (i,g),k in book.items():
            require(codes[i,g]==original["rows"][i]["r"+str(g)],name)
            if i in skipped:
                require(codes[i,g]=="0000000000",name)
                headers.append(header(w/"jobs"/k,logs[w.name,k]))
        for i in range(4):
            traces.append(trace(p,i,logs[w.name,f"Solve{i}{t}"]))
        for mask in range(16):
            first=[(i,1+((mask>>i)&1)) for i in range(4)]
            second=[(i,3-g) for i,g in first]
            full_candidates=[k for k,j in zip(second,first) if codes[j]=="2"*10]
            inputs.append(dict(first=[codes[k] for k in first], second=[codes[k] for k in second]))
            def cost(group):
                return sum(rates[k] for k in group if k[0] not in skipped)
            data.append(dict(q=name, mask=mask, clean=not row["异常"], base=original["all"],
                             first=cost(first), extra=cost(second), n=4-len(skipped),
                             perfect_extra=cost(full_candidates), perfect_n=len(full_candidates),
                             perfect_63=codes[first[3]]=="2"*10 and codes[second[3]]=="2"*10,
                             full=sum(rates.values())))
    require(len(data)==800 and len(headers)==14, "scope")
    for rec,z in zip(data,fit(inputs),strict=True):
        a,b=rec["base"],z["final"]
        require(b["Y"]==a["Y"] and abs(b["d"]-a["d"])<1e-9 and b["joint"]==a["joint"]
                and z["init"]["valid"] and b["valid"], rec["q"])
        require(rec["perfect_63"]==(b["Y"][3]==100),rec["q"])
        rec["fitted"]=z
    return total,dict(stages),data,traces,headers


def summarize(mode, rows, overhead):
    vals=[]
    for r in rows:
        z=r["fitted"]
        repeat=z["review"][mode]
        g=z["final"] if repeat else z["init"]
        ref=r["base"]
        cost=r["full"] if mode=="full" else r["first"]+repeat*r["extra"]
        vals.append(dict(评分token=cost,场次=8 if mode=="full" else r["n"]*(1+repeat),
                         EDI=g["d"],绝对偏差=abs(g["d"]-ref["d"]),复评=repeat,
                         超170=g["high"],超170判定变化=(g["high"]!=(ref["d"]>170)),
                         初步满分数63=g["Y"][3]==100,确认满分数63=r["perfect_63"],
                         核满分另加场次=0 if repeat else r["perfect_n"],
                         核满分另加token=0 if repeat else r["perfect_extra"],
                         联合达标=g["joint"],联合判定变化=g["joint"]!=ref["joint"]))
    n=len({r["q"] for r in rows})
    mean=lambda key:st.mean(float(r[key]) for r in vals)
    s={k:mean(k)*(1 if k in ("EDI","绝对偏差") else n) for k in vals[0]}
    if overhead is not None:
        s.update(总token=overhead+s["评分token"],每题token=(overhead+s["评分token"])/n,含满分核验每题token=(overhead+s["评分token"]+s["核满分另加token"])/n)
    return dict(流程=LABELS[mode],题数=n,**s)


def main():
    total,stages,data,traces,headers=items()
    OUT.mkdir(parents=True,exist_ok=True)
    write("题面重读.csv",traces)
    overhead=total-stages["双评"]
    stats=[]
    for label,sub in [("全部",data),("只取甲",[r for r in data if r["mask"]==0]),
                      ("只取乙",[r for r in data if r["mask"]==15]),
                      ("完整交卷",[r for r in data if r["clean"]]),
                      ("W50–W61",data[:384]),("W62–W74",data[384:])]:
        for mode in ("full","explore","select","joint","wide"):
            stats.append(dict(范围=label,**summarize(mode,sub,overhead if len(sub) in [50,800] else None)))
    write("方案对照.csv",stats)
    write("逐题回放.csv",[dict(题号=r["q"],首评组合="".join("乙" if r["mask"]>>i&1 else "甲" for i in range(4)),
        完整交卷=r["clean"],送评卷数=r["n"],首评token=r["first"],补评token=r["extra"],
        首评EDI=r["fitted"]["init"]["d"],双评EDI=r["base"]["d"],
        首评联合=r["fitted"]["init"]["joint"],双评联合=r["base"]["joint"],
        首评满分63=r["fitted"]["init"]["Y"][3]==100,确认满分63=r["perfect_63"],
        单独核满分token=r["perfect_extra"],临界复评=r["fitted"]["review"]["select"],联合复评=r["fitted"]["review"]["joint"]) for r in data])
    sum63=lambda key:sum(z[key] for z in traces if z["档位"]=="6.3 Astra")
    extra=round(stats[1]["场次"])-50
    prof=dict(原始分项=stages,原总量=total,单评免空卷后=stats[1]["总token"],
              空卷各次读公共材料差额=headers,公共材料均值=st.mean(headers),额外公共材料次数=extra,
              公共材料重复量级=st.mean(headers)*extra,
              重读=sum63("重读"),完全重复=sum63("与此前某次输出完全相同"),
              可匹配=sum63("可匹配"),重读差额=sum63("差额"))
    (OUT/"输入分析.json").write_text(json.dumps(prof,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps(prof,ensure_ascii=False))
    for x in stats[:5]:
        print(x["流程"],*[round(x[k],4) for k in ("每题token","场次","EDI","绝对偏差","超170判定变化","联合判定变化")])
    return stats,prof


if __name__=="__main__":
    main()
