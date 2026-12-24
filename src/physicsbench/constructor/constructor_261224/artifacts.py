"""Validate the private chain of evidence and render only whitelisted public fields."""
from graphlib import TopologicalSorter
import re

from ...core.public_materials import check_public_materials
from ...store import write_file, write_json
from ...tasks import files_in
from .prompts import WEIGHTS
from .sessions import copy, fields, require


def ids(values):
    require(isinstance(values, list) and all(isinstance(v, str) and v.strip() for v in values),
            "Expected a list of identifiers")
    require(len(set(values)) == len(values), "Duplicate identifiers")
    return set(values)


def indexed(rows, *names):
    require(isinstance(rows, list) and rows, "Missing or empty list of entries")
    for row in rows:
        fields(row, "id", *names)
    ids([r["id"] for r in rows])
    return {row["id"]: row for row in rows}


def graph(draft, kind):
    fields(draft, "question")
    nodes = indexed(draft["nodes"], "kind", "claim", "locator")
    targets = ids(draft["targets"])
    require(targets and targets <= nodes.keys(), "Missing or unknown target")
    edges = {}
    for key, node in nodes.items():
        parents = ids(node["depends_on"])
        role = node["kind"]
        require(role in ("prior", "observation", "decision", "result") and parents <= nodes.keys(),
                f"Invalid role or dependency for {key}")
        require(bool(parents) == (role in ("decision", "result")), f"Invalid evidence chain for {key}")
        edges[key] = parents
    order = list(TopologicalSorter(edges).static_order())
    relevant = targets.copy()
    for key in reversed(order):
        if key in relevant:
            relevant.update(edges[key])
    require(relevant == nodes.keys(), "Every node must contribute to a target")
    require(all(nodes[key]["kind"] == "result" for key in targets), "Targets must be results")
    require(any(n["kind"] == "decision" for n in nodes.values()), "Missing consequential decision")
    if kind == "experimental_physics":
        require(any(n["kind"] == "observation" for n in nodes.values()), "Missing actual measurements")


def problem(draft, research, directory, kind):
    fields(draft, "statement")
    rows = indexed(draft["requirements"], "request")
    require(list(rows) == [f"r{i+1}" for i in range(len(rows))], "Use sequential neutral IDs r1, r2, ...")
    mapping = draft["mapping"]
    require(isinstance(mapping, dict) and mapping.keys() == rows.keys(), "Map every public requirement")
    targets = [ids(values) for values in mapping.values()]
    require(all(targets) and set.union(*targets) == set(research["targets"]), "Target coverage mismatch")
    allowed = {n["id"] for n in research["nodes"] if n["kind"] in ("prior", "observation")}
    require(isinstance(draft["disclosure"], list) and draft["disclosure"], "Missing disclosure evidence")
    for row in draft["disclosure"]:
        fields(row, "node", "basis")
        require(row["node"] in allowed, "Do not disclose decisions or results")
    public = directory / "problem"
    public_rows = [{"id": key, "request": row["request"]} for key, row in rows.items()]
    write_file(public / "statement.md", draft["statement"] + "\n")
    write_json(public / "requirements.json", public_rows)
    spec = ["提交 submission.md，按成果编号作答。说明建模假设、关键选择及依据、定量推导或计算、"
            "独立验证、预测及适用范围。可使用任何有物理依据的方法。"]
    spec.extend(f"- {r['id']}  {r['request']}" for r in public_rows)
    write_file(public / "submission_spec.md", "\n\n".join(spec) + "\n")
    data = directory / "data"
    assets = files_in(data) if data.exists() else []
    if kind == "experimental_physics":
        require(assets, "Experimental tasks need measurements in data/")
    for asset in assets:
        name = asset.relative_to(directory).as_posix()
        require(re.fullmatch(r"data/[A-Za-z0-9_-]+\.(csv|tsv|txt|json|npy|npz|h5|hdf5|fits)", name)
                and name in draft["statement"] and asset.stat().st_size, f"Invalid or unlisted asset {name}")
        copy(asset, public / name)
    check_public_materials(public)


def answer(draft, requirements, directory, kind):
    keys = ("derivation", "result", "verification", "limits", "locator")
    items = indexed(draft["items"], *keys)
    require(items.keys() == requirements, "Reference must answer every public requirement")
    sections = []
    for key, row in items.items():
        sections.extend([f"## {key}", *(f"**{title}**\n\n{row[k]}" for k, title in
                         zip(keys, ("推导", "结果", "验证", "适用范围与替代方案", "原文核对"), strict=True))])
    write_file(directory / "solution/answer.md", "\n\n".join(sections) + "\n")
    if kind != "theoretical_physics":
        program = directory / "replay.py"
        require(program.is_file() and program.stat().st_size, "Missing numerical replay.py")
        try:
            compile(program.read_bytes(), "replay.py", "exec")
        except SyntaxError as exc:
            raise ValueError(f"Invalid reference program: {exc}") from exc
        copy(program, directory / "solution/replay.py")


def rubric(draft, requirements):
    criteria = indexed(draft["criteria"], "description", "full", "partial", "zero", "alternatives")
    require(criteria.keys() == WEIGHTS.keys(), "Expected the five research dimensions")
    covered = set()
    for key, row in criteria.items():
        require(type(row["points"]) is int and row["points"] == WEIGHTS[key], f"Invalid weight for {key}")
        links = ids(row["requirements"])
        require(links and links <= requirements, "Grading must reference public requirements")
        require(len({row[k].strip() for k in ("full", "partial", "zero")}) == 3, "Indistinct scoring levels")
        covered.update(links)
    require(covered == requirements, "Unscored public requirement")
