"""Materialize an author brief, validate a package, and grade declared outputs."""
import json
import math
import re
import uuid
import shutil
import tempfile
from pathlib import Path

from .store import DATA, DOMAINS, PKG, TASKS, read_json, slug, write_json, write_file

ERRORS = {"passed", "concept", "derivation", "calculation", "incomplete"}


def new_task(record, name, parent=TASKS):
    dest = parent / slug(name)
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent) as temp:
        work = Path(temp) / name
        (work / "problem").mkdir(parents=True)
        (work / "answer").mkdir()
        (work / "editorial").mkdir()
        if record["visibility"] == "private":
            write_file(work / ".gitignore", "*\n")
        write_json(work / "editorial/source.json", record)
        if record["source"] == "manual":
            shutil.copyfile(DATA / "documents" / record["document"], work / "editorial" / record["document"])
        shutil.copyfile(PKG / "guides/author.md", work / "editorial/author.md")
        write_json(work / "task.json", dict(title=record["title"], source_id=record["id"], source_url=record["url"],
                   source_date=record["date"], visibility=record["visibility"], domain=record["domain"],
                   method="", stage="draft", scope=""))
        if dest.exists():
            raise ValueError(f"Task already exists: {name}")
        work.rename(dest)
    return dest


def files_in(folder):
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError(f"Expected a plain directory: {folder.name}")
    paths = sorted(folder.rglob("*"))
    if any(p.is_symlink() or not (p.is_file() or p.is_dir()) for p in paths):
        raise ValueError(f"Only plain files and directories allowed in {folder.name}")
    return [p for p in paths if p.is_file()]


def finite(x):
    return type(x) in (float, int) and abs(x) <= 1.7976931348623157e308 and math.isfinite(x)


def passed(value, rule):
    target = rule["expected"]
    if rule["kind"] == "choice":
        return type(value) is str and value == target
    def close(v, expected):
        if not finite(v):
            return False
        if rule["atol"] == 0:
            return v == expected
        return abs(v - expected) <= rule["atol"]
    if rule["kind"] == "number":
        return close(value, target)
    return isinstance(value, list) and len(value) == len(target) and all(
        close(v, e) for v, e in zip(value, target))


def rubric_text(rules):
    lines = ["# 评分标准", "", "总分 100。客观项由脚本逐项核验，主观项依据提交中的推导与证据给分。", ""]
    for label, group in (("客观", "objective"), ("主观", "subjective")):
        lines += [f"## {label}分（{sum(r['points'] for r in rules[group])}）", ""]
        for r in rules[group]:
            lines.append(f"- **{r['id']} · {r['points']} 分**　{r['description']}")
            if group == "objective":
                lines.append(f"  答案字段 `{r['field']}`，目标 `{json.dumps(r['expected'], ensure_ascii=False)}`"
                             + (f"，逐值绝对容差 {r['atol']}。" if r["kind"] != "choice" else "。"))
        lines.append("")
    return "\n".join(lines)


def validate(task, render=False):
    for part in ("problem", "answer"):
        files_in(task / part)
    if task.is_symlink() or (task / "task.json").is_symlink():
        raise ValueError("Expected a regular task and manifest")
    meta = read_json(task / "task.json")
    if meta.get("stage") not in ("generated", "pilot", "reviewed"):
        raise ValueError("Complete the author brief first")
    if meta.get("visibility") not in ("private", "public") or meta.get("domain") not in DOMAINS:
        raise ValueError("Set visibility and a D1–D9 domain")
    for field in ("source_id", "source_date", "title", "scope", "method"):
        if not isinstance(meta.get(field), str) or not meta[field].strip():
            raise ValueError(f"Missing task metadata: {field}")
    source_file = task / "editorial/source.json"
    if source_file.exists():
        source = read_json(source_file)
        if source["id"] != meta["source_id"] or (source["visibility"] == "private" and meta["visibility"] == "public"):
            raise ValueError("Task provenance or visibility conflicts with its source")
    for path in ("problem/problem.md", "answer/answer.md"):
        if not (task / path).read_text(encoding="utf-8").strip():
            raise ValueError(f"Empty {path}")
    rules = read_json(task / "answer/rubric.json")
    obj, sub = rules["objective"], rules["subjective"]
    ids = set()
    for r in obj + sub:
        if not r.get("description") or not r.get("id") or r["id"] in ids or type(r["points"]) != int or r["points"] <= 0:
            raise ValueError("Each criterion needs a unique id, description and positive integer points")
        ids.add(r["id"])
    weight = sum(r["points"] for r in obj)
    if not (50 < weight < 100 and sum(r["points"] for r in sub) == 100 - weight):
        raise ValueError("Require >50 objective points, >0 and <50 subjective points, exactly 100 total")
    reference = read_json(task / "answer/reference.json")
    for r in obj:
        kind, target = r["kind"], r["expected"]
        if kind == "choice":
            ok = isinstance(target, str) and bool(target)
        elif kind in ("number", "vector"):
            ok = finite(r["atol"]) and r["atol"] >= 0 and (finite(target) if kind == "number"
                 else isinstance(target, list) and len(target) > 0 and all(finite(t) for t in target))
        else:
            ok = False
        if not ok or not passed(reference.get(r["field"]), r):
            raise ValueError(f"Invalid objective criterion or reference mismatch: {r['id']}")
    # A generated "format example" can accidentally be the complete answer.
    prompt = (task / "problem/problem.md").read_text(encoding="utf-8")
    for block in re.findall(r"```(?:json)?[ \t]*\n(.*?)\n```", prompt, re.I | re.S):
        try:
            example = json.loads(block)
        except ValueError:
            continue
        if isinstance(example, dict) and all(passed(example.get(r["field"]), r) for r in obj):
            raise ValueError("The problem's JSON example reveals the objective reference. Use field names or empty placeholders.")
    md = rubric_text(rules)
    if render:
        write_file(task / "answer/rubrics.md", md)
    elif (task / "answer/rubrics.md").read_text(encoding="utf-8") != md:
        raise ValueError("rubrics.md differs from rubric.json; use validate --render")
    return meta, rules


def objective_score(rules, submission):
    rows = []
    for r in rules["objective"]:
        value = submission.get(r["field"])
        ok = passed(value, r)
        rows.append(dict(id=r["id"], points=r["points"] if ok else 0, maximum=r["points"],
                         category="passed" if ok else "incomplete" if value is None else "calculation",
                         reason=f"{r['field']} = {str(value)[:200]}"))
    return rows


def grade(run, review=None, judge=None):
    meta = read_json(run / "run.json")
    if meta["status"] != "submitted":
        raise ValueError("This run has no gradable submission")
    rules = read_json(run / "reference/rubric.json")
    rows = objective_score(rules, read_json(run / "submission.json"))
    sub = []
    if review is not None:
        if not isinstance(judge, str) or not judge.strip():
            raise ValueError("A reviewer name or model id is required")
        expected = {r["id"]: r for r in rules["subjective"]}
        if not isinstance(review, list) or len(review) != len(expected) or {r["id"] for r in review} != expected.keys():
            raise ValueError("Review must contain every subjective criterion exactly once")
        for r in review:
            weight = expected[r["id"]]["points"]
            if (not finite(r["points"]) or not 0 <= r["points"] <= weight or not isinstance(r.get("reason"), str)
                    or not r["reason"].strip() or r.get("category") not in ERRORS):
                raise ValueError(f"Invalid score, category or evidence for {r['id']}")
            sub.append(dict(id=r["id"], points=r["points"], maximum=weight, category=r["category"], reason=r["reason"]))
    total_obj = sum(r["points"] for r in rows)
    result = dict(objective=rows, subjective=sub, objective_score=total_obj,
                  objective_max=sum(r["maximum"] for r in rows),
                  subjective_score=sum(r["points"] for r in sub) if sub else None,
                  total=total_obj + sum(r["points"] for r in sub) if sub else None, judge=judge)
    if (run / "grade.json").exists() and review is None:
        return read_json(run / "grade.json")
    if review is not None:
        write_json(run / "reviews" / (uuid.uuid4().hex + ".json"), result)
    write_json(run / "grade.json", result)
    return result
