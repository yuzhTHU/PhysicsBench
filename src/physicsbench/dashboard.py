"""Export a self-contained, public-only report. Raw runs and answers stay local."""
import json
from datetime import date

from .store import DOMAINS, PKG, RUNS, TASKS, catalogue, database, now, read_json, three_months_before, write_file


def dashboard(path, editorial=False):
    with database() as db:
        records = [r for r in catalogue(db) if editorial or r["visibility"] == "public"]
        syncs = [dict(r) for r in db.execute("SELECT * FROM fetches ORDER BY id DESC")]
    sources = [{k: r.get(k) for k in ("id", "source", "title", "date", "url", "domain", "tags", "status")}
               for r in sorted(records, key=lambda r: (r["date"], r["id"]), reverse=True)]
    tasks, runs = [], []
    for mf in sorted(TASKS.glob("*/task.json")):
        task = read_json(mf)
        if ((task["visibility"] != "public" and not editorial) or task["stage"] not in
                (("generated", "pilot", "reviewed") if editorial else ("pilot", "reviewed"))):
            continue
        task_id = mf.parent.name
        rules = read_json(mf.parent / "answer/rubric.json")
        tasks.append({**{k: task[k] for k in ("title", "scope", "domain", "source_id", "source_date", "source_url", "stage", "method")},
                      "id": task_id, "problem": (mf.parent / "problem/problem.md").read_text(),
                      "objective": sum(r["points"] for r in rules["objective"])})
        if editorial:
            tasks[-1]["answer"] = (mf.parent / "answer/answer.md").read_text()
            tasks[-1]["rubric"] = (mf.parent / "answer/rubrics.md").read_text()
        for rf in sorted((RUNS / task_id).glob("run_*/run.json")):
            r = read_json(rf)
            if r.get("visibility") != "public" and not editorial:
                continue
            grade_file = rf.parent / "grade.json"
            g = read_json(grade_file) if grade_file.is_file() else {}
            runs.append({**{k: r.get(k) for k in ("id", "task", "task_version", "harness", "harness_version", "model", "started", "status", "seconds", "calls", "timed_out", "call_limit_reached")},
                         **{k: g.get(k) for k in ("objective_score", "objective_max", "subjective_score", "total", "judge")}})
            runs[-1]["criteria"] = [dict(group=group, **{k: item[k] for k in
                                    (("id", "points", "maximum", "category", "reason") if editorial else
                                     ("id", "points", "maximum", "category"))})
                                    for group in ("objective", "subjective") for item in g.get(group, [])]
            if editorial and (rf.parent / "submission.json").is_file():
                runs[-1]["submission_text"] = (rf.parent / "submission.json").read_text(encoding="utf-8")
    runs.sort(key=lambda r: r["started"], reverse=True)
    latest = next((row["as_of"] for row in syncs if row["error"] is None), None)
    window = [three_months_before(date.fromisoformat(latest)).isoformat(), latest] if latest else None
    data = dict(window=window, editorial=editorial, updated=now(), domains=DOMAINS, sources=sources, tasks=tasks, runs=runs, fetches=syncs[:60])
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c").replace("&", "\\u0026")
    web = PKG / "web"
    html = (web / "dashboard.html").read_text().replace("/* STYLE */", (web / "dashboard.css").read_text())
    html = html.replace("/* APP */", (web / "dashboard.js").read_text()).replace("<!-- PAYLOAD -->", payload)
    write_file(path, html)
