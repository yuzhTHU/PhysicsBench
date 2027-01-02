"""Two-stage anonymous review. Dispatch and audit belong to the isolated host runner."""
from pathlib import Path
import json
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent / "engine"
ARCHIVE = HERE.parents[1] / "实验记录"
MODES = ("explore", "select", "joint", "wide", "full")
sys.dont_write_bytecode = True
sys.path.insert(0, str(ENGINE))
from incident import accepted
from run import hashes


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def require(condition, message):
    if not condition:
        raise ValueError(str(message))


def fit(items):
    return json.loads(subprocess.run(
        ["node", str(HERE / "grade.js")], input=json.dumps(items),
        capture_output=True, text=True, check=True).stdout)


def prepare(p):
    """Use original anonymizer in a separate interpreter with dispatch disabled."""
    require(__debug__, "prepare needs Python assertions")
    p = p.resolve()
    require(p.name in ("A", "B") and not p.is_relative_to(ARCHIVE), p)
    require(not (p/"anon.json").exists(), "anonymous mapping already exists")
    subprocess.run([sys.executable, "-I", "-B", "-c",
        "import sys; sys.path.insert(0, sys.argv[1]); import exam; "
        "exam.batch=lambda specs: None; exam.rate()", str(ENGINE), p.name],
        cwd=p.parent, check=True)


def empty(p, i):
    """Missing replies, timeouts or a short answer alone do not qualify."""
    w = p.parent
    name = f"Solve{i}{p.name}"
    j = w/"jobs"/name
    tag = p/"no_submission"/str(i)
    if not tag.is_file() or not tag.read_text().strip():
        return False
    meta = read(j/"job.json")
    if meta["rc"] != 0 or meta["initial"] != meta["final"]:
        return False
    if (j/"output").is_symlink() or any(x.is_file() or x.is_symlink() for x in (j/"output").rglob("*")):
        return False
    events = [json.loads(s) for s in (j/"events.jsonl").read_text().splitlines()]
    receipt = [e["item"]["text"] for e in events if e.get("item",{}).get("phase")=="final_answer"]
    return bool(events and events[-1]["type"]=="turn.completed" and receipt
                and tag.read_text().strip()==receipt[-1].strip() and len(receipt[-1])<280)


def slots(p):
    """Validate both locked copies against the same frozen sources, including attachments."""
    w, t, f = p.parent, p.name, p/"frozen"
    snap, mapping, log = read(p/"frozen.json"), read(p/"anon.json"), read(w/"audit.json")
    require(t in ("A", "B") and hashes(f)==snap["files"] and hashes(p/"public")==snap["public"], p)
    require(set(snap["public"])=={"exam.txt","question.txt"} and
            all(snap["files"][k]==v for k,v in snap["public"].items()), p)
    for n in ("rule.md", "grading.js", "exam.txt", "rater.txt", "solver.txt"):
        require((f/n).read_bytes()==(ENGINE/"base/frozen"/n).read_bytes(), n)
    common = []
    for title, n in [("公开题面","question.txt"), ("考试说明","exam.txt"),
                     ("科学参考","reference.md"), ("评分证据","rubric.md")]:
        common += ["## "+title, (f/n).read_text().strip()]
    common = "\n\n".join(common)
    book, skipped = {}, set()
    require(len(mapping)==8 and len({v["blind"] for v in mapping.values()})==8, p)
    for i in range(4):
        solver = f"Solve{i}{t}"
        require(accepted(w, solver, log[solver]), solver)
        j = w/"jobs"/solver
        meta = read(j/"job.json")
        require(meta["initial"]==snap["public"] and meta["start"]>=snap["at"], solver)
        out = j/"output"
        require(not out.is_symlink() and not any(x.is_symlink() for x in out.rglob("*")), out)
        require({**meta["initial"], **hashes(out)}==meta["final"], solver)
        cwd = meta["cmd"][-2].encode()
        answer = (out/"answer.txt").read_text() if (out/"answer.txt").exists() else ""
        if empty(p, i):
            skipped.add(i)
        require(answer.strip() or (p/"no_submission"/str(i)).is_file(), solver)
        files = {str(x.relative_to(out)):x.read_bytes().replace(cwd,b".")
                 for x in out.rglob("*") if x.is_file() and x!=out/"answer.txt" and "__pycache__" not in x.parts}
        for g in (1,2):
            (k,) = [k for k,d in mapping.items() if (d["m"],d["g"])==(i,g)]
            a = mapping[k]["blind"]
            require(re.fullmatch(f"Rate{g}_[0-3]{t}",k) and re.fullmatch("V[0-9a-f]{8}",a), k)
            d = w/"inbox"/k
            require({x.name for x in d.iterdir()}=={"pack1.md","rule.md","details",a}, k)
            require(not any(x.is_symlink() for x in d.rglob("*")), k)
            require((d/"rule.md").read_bytes()==(f/"rule.md").read_bytes() and
                    hashes(d/"details")==hashes(f/"details"), k)
            require((d/"pack1.md").read_text()=="\n\n".join(["# 匿名号 "+a,common,"## 匿名答卷",answer]),k)
            require({str(x.relative_to(d/a)):x.read_bytes() for x in (d/a).rglob("*") if x.is_file()}==files,k)
            book[i,g]=k
    return book, skipped, common


def marks(p, k):
    w = p.parent
    audit, job = read(w/"audit.json"), w/"jobs"/k
    meta = read(job/"job.json")
    require(accepted(w,k,audit[k]) and meta["initial"]==hashes(w/"inbox"/k) and meta["rc"]==0, k)
    require(audit[k]["model"]=="gpt-6.3-astra" and audit[k]["effort"]=="high", k)
    change=hashes(job/"output")
    require(set(change)=={"marks.tsv"} and {**meta["initial"],**change}==meta["final"], k)
    v = (job/"output/marks.tsv").read_text().strip().split("\t")
    require(len(v)==3 and v[0]==read(p/"anon.json")[k]["blind"] and
            re.fullmatch("[012]{10}",v[1]) and v[2].strip() and len(v[2].splitlines())==1, k)
    return v[1]


def solver_prompt(p):
    """Pilot only. The solver receives only the same two public files."""
    public = p/"public"
    require(hashes(public)==read(p/"frozen.json")["public"] and
            set(hashes(public))=={"question.txt","exam.txt"}, p)
    text = (ENGINE/"base/frozen/solver.txt").read_text()
    return (text+"\n以下是两份公开文件的全文。请直接使用，需要核对时定位到具体条件即可。"
            "保留完整推导、计算和独立检验。\n\n"+
            "\n\n".join("## "+n+"\n"+(public/n).read_text() for n in ("exam.txt","question.txt")))


def rater_prompt(p, common, pilot=False):
    prompt = (p/"frozen/rater.txt").read_text()
    if not pilot:
        return prompt
    # Keep the untrusted submission out of the instruction and the common prefix.
    a, b = prompt.index("请先读 rule.md"), prompt.index("附件在各匿名号")
    return (prompt[:a]+"请先完整阅读下附的规则、题面和核查材料。再从 pack1.md 首行读取匿名号，"
            "并从第一个独占一行的“## 匿名答卷”起读取全部卷文，检查是否截断。可随时查核原文件。"+
            prompt[b:]+"\n\n以下为只供核查的材料。\n\n"+(p/"frozen/rule.md").read_text()+"\n\n"+common)


def assess(p, dispatch, audit, mode="explore", pilot=False, check_perfect=False):
    """Return a new result; never write original scores or invent a second rating.
    dispatch(specs) runs only the specified isolated jobs. audit() refreshes audit.json.
    """
    require(mode in MODES, mode)
    book, skipped, common = slots(p)
    if mode=="full":
        skipped=set()
    w = p.parent
    prompt = rater_prompt(p,common,pilot)
    used = []
    def group(g, positions=range(4)):
        keys = sorted(book[i,g] for i in positions if i not in skipped)
        specs=[(k,w/"inbox"/k,prompt,"gpt-6.3-astra","high") for k in keys
               if not (w/"jobs"/k).exists()]
        if specs:
            dispatch(specs)
            audit()
        for k in keys:
            require(read(w/"jobs"/k/"job.json")["cmd"][-1]==prompt,k)
        used.extend(keys)
        return ["0000000000" if i in skipped else marks(p,book[i,g]) for i in positions]
    codes = {"first":group(1)}
    decision = fit([codes])[0]
    if decision["review"][mode]:
        codes["second"]=group(2)
        decision=fit([codes])[0]
    # A perfect average requires two perfect marks. Keep this one-sided check
    # separate from the four-grade EDI so it cannot shift the reported average.
    candidates=[i for i,c in enumerate(codes["first"]) if c=="2"*10]
    confirmed=None
    if "second" in codes:
        confirmed=[i for i in candidates if codes["second"][i]=="2"*10]
    elif check_perfect:
        codes["perfect_check"]=dict(zip(candidates,group(2,candidates),strict=True))
        confirmed=[i for i,v in codes["perfect_check"].items() if v=="2"*10]
    sessions=read(w/"audit.json")
    all_jobs=used+[f"Solve{i}{p.name}" for i in range(4)]
    require(len({sessions[k]["thread"] for k in all_jobs})==len(all_jobs), "session reused")
    return dict(mode=mode,pilot=pilot,skipped=sorted(skipped),confirmed_full=confirmed,jobs=used,codes=codes,
                first=decision["init"],all=decision.get("final",decision["init"]))
