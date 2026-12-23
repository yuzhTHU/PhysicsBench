"""Validate the private plan and render the public contract without a blind rewrite."""

import csv
import re
from pathlib import Path
from shutil import copyfile, rmtree

from ..core.public_materials import PUBLIC_ASSET_TYPES, check_input_size, check_public_materials
from ..store import read_json, sha, write_file, write_json
from .numeric_grade import criterion_matches
from .research_graph import array, record, text

RESEARCH = "construct/research.json"
PUBLIC = "construct/public.json"
DERIVATION = "construct/derivation.json"
CASES = "construct/scoring_cases.json"
RUBRIC = "grading/rubric.json"
REQUIREMENTS = "problem/requirements.json"
_ID = re.compile(r"[a-z][a-z0-9_]*")
_FILENAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")


def _strings(value, *fields):
    return {key: text(item) for key, item in record(value, *fields).items()}


def _ids(value):
    ids = list(map(text, array(value)))
    if len(set(ids)) != len(ids):
        raise ValueError("Expected unique IDs")
    return ids


OUT_OF_SCOPE_KINDS = ("review", "editorial", "no_original_physics", "unsuitable_type", "discipline_mismatch")
UNSUITABLE_KINDS = ("insufficient_evidence", "missing_open_data", "unsolvable")


def read_research(work: Path, graph_type):
    data = read_json(work / RESEARCH)
    if isinstance(data, dict) and "out_of_scope" in data:
        reason = record(data, "out_of_scope", "reason", "source_locator")
        if reason["out_of_scope"] not in OUT_OF_SCOPE_KINDS:
            raise ValueError(f"out_of_scope must be one of {OUT_OF_SCOPE_KINDS}")
        return {key: text(value) for key, value in reason.items()}
    graph = graph_type.from_dict(data)
    if not graph.target_result_ids:
        raise ValueError("The graph must explicitly declare its target result IDs")
    return graph


def _unsuitable(draft: dict) -> dict:
    reason = record(draft, "unsuitable", "reason", "source_locator")
    if reason["unsuitable"] not in UNSUITABLE_KINDS:
        raise ValueError(f"unsuitable must be one of {UNSUITABLE_KINDS}")
    return {key: text(value) for key, value in reason.items()}


def read_public(work: Path, graph, sources: Path, measured: bool, *, numeric: bool = False) -> dict:
    draft = read_json(work / PUBLIC)
    if isinstance(draft, dict) and "unsuitable" in draft:
        return _unsuitable(draft)
    fields = ("question", "inputs", "objectives", "assets")
    if measured:
        fields += ("tables",)
    elif isinstance(draft, dict) and "tables" in draft:
        if draft["tables"] != []:
            raise ValueError("Remove tables from this public plan. Specify a documented prior under inputs "
                             "or an existing source file under assets.")
        draft.pop("tables")  # Older plans used an empty array for non-experimental tasks.
    plan = record(draft, *fields)
    eligible = graph.ids_of("required_prior", "contextual_prior", "observation")
    inputs = [_strings(row, "id", "use", "content", "source_locator", "basis") for row in array(plan["inputs"])]
    public_ids = _ids([row["id"] for row in inputs])
    if invalid := set(public_ids) - eligible:
        raise ValueError(f"Public inputs contain ineligible IDs {sorted(invalid)}; use only {sorted(eligible)}")
    if invalid_roles := [(row["id"], row["use"]) for row in inputs if row["use"] not in ("premise", "calibration", "context")]:
        raise ValueError(f"Public inputs have invalid roles {invalid_roles}; use premise, calibration or context")

    objectives = []
    covered = set()
    for row in array(plan["objectives"]):
        row = record(row, "id", "request", "scope", "format", "result_ids")
        item = {key: text(row[key]) for key in ("id", "request", "scope", "format")}
        if not _ID.fullmatch(item["id"]):
            raise ValueError(f"Invalid deliverable ID: {item['id']}")
        result_ids = _ids(row["result_ids"])
        if not result_ids or set(result_ids) - graph.targets:
            raise ValueError(f"{item['id']} must assess declared target results only")
        covered.update(result_ids)
        objectives.append({**item, "result_ids": result_ids})
    _ids([row["id"] for row in objectives])
    if covered != graph.targets:
        raise ValueError(f"Unassigned target results: {sorted(graph.targets - covered)}")

    names = set()
    assets = []
    for item in array(plan["assets"]):
        item = _strings(item, "source_path", "filename", "source_locator", "description")
        rel = Path(item["source_path"])
        name = item["filename"]
        candidate = sources / rel
        if (not rel.is_relative_to("data") or ".." in rel.parts or candidate.is_symlink()
                or not candidate.is_file() or not candidate.resolve().is_relative_to(sources / "data")
                or candidate.suffix.lower() != Path(name).suffix.lower()
                or not _FILENAME.fullmatch(name) or Path(name).suffix.lower() not in PUBLIC_ASSET_TYPES
                or name in names):
            raise ValueError(f"Invalid or unavailable source asset {rel} as {name}")
        if rel.is_relative_to("data/columns"):
            report = read_json(sources / "columns.json")
            if report["paper_sha256"] != sha(sources / "reference.pdf") or not any(
                    row.get("status") == "candidate" and row.get("file") == rel.as_posix()
                    and row.get("file_sha256") == sha(candidate) for row in report["files"]):
                raise ValueError("Unverified projected table")
        names.add(name)
        assets.append(item)
    check_input_size(sources / item["source_path"] for item in assets)
    tables = []
    for item in array(plan.get("tables", [])):
        item = record(item, "filename", "source_locator", "description", "columns", "rows")
        name = text(item["filename"])
        if not _FILENAME.fullmatch(name) or Path(name).suffix != ".csv" or name in names:
            raise ValueError(f"Invalid measured table filename {name!r}; use a unique plain CSV name such as observations.csv")
        cols = _ids(item["columns"])
        rows = array(item["rows"])
        if not cols or not rows or any(len(array(row)) != len(cols)
                                       or any(type(value) not in (int, float, str) for value in row) for row in rows):
            raise ValueError(f"Expected a nonempty rectangular measured table: {name}")
        names.add(name)
        tables.append({**item, "filename": name, "columns": cols, "description": text(item["description"]),
                       "source_locator": text(item["source_locator"])})
    if measured and not assets and not tables:
        raise ValueError("Experimental tasks require actual pre-inference measurements in the package")

    result = {"question": text(plan["question"]), "inputs": inputs, "objectives": objectives, "assets": assets}
    if measured:
        result["tables"] = tables
    return result


def check_theory_brief(plan: dict) -> None:
    """Catch overt numbered subquestions before the semantic disclosure review."""
    question = plan["question"]
    # Require list boundaries so terms like O(1), U(1) and SU(2) are unaffected.
    labels = re.findall(r"(?:^|[：:；;。？！?!\n])[ \t]*(?:[（(]([12一二])[）)]|([12一二])[、.](?!\d))",
                        question)
    marks = [a or b for a, b in labels]
    if ("①" in question and "②" in question) or any(first in marks and second in marks for first, second in (("1", "2"), ("一", "二"))):
        raise ValueError("Frame one integrated research question. Move the numbered research steps to "
                         "private objectives. Retain all independent physical settings and quantitative scope.")


def render_public(task: Path, plan: dict, material_dir: str, numeric: bool, *, sources: Path | None = None,
                  harbor: bool = False) -> None:
    sources = task / "sources" if sources is None else sources
    root = task
    if harbor:
        task = root / "task/environment"
        material_dir = "public/materials"
    problem = task / ("public" if harbor else "problem")
    folder = task / material_dir
    if folder.exists():
        rmtree(folder)
    materials = []
    for item in plan["assets"]:
        folder.mkdir(parents=True, exist_ok=True)
        copyfile(sources / item["source_path"], folder / item["filename"])
        materials.append(item)
    for item in plan.get("tables", []):
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / item["filename"]).open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(item["columns"])
            writer.writerows(item["rows"])
        materials.append(item)

    sections = ["# 研究问题", plan["question"]]
    for role, title in (("premise", "给定条件"), ("calibration", "标定与校验"), ("context", "研究背景")):
        facts = [row["content"] for row in plan["inputs"] if row["use"] == role]
        if facts:
            sections.extend([f"## {title}", *facts])
    if materials:
        sections.append("## 随题材料")
        for item in materials:
            relative = (folder / item["filename"]).relative_to(problem).as_posix()
            sections.append(f"- [{item['filename']}]({relative})。{item['description']}")
    sections.append("## 交付成果")
    projected = [{key: row[key] for key in ("id", "request", "scope", "format")} for row in plan["objectives"]]
    for item in projected:
        sections.extend([f"### {item['id']}", item["request"], item["scope"]])
    if not harbor:
        write_file(problem / "statement.md", "\n\n".join(sections) + "\n")
    write_json(problem / "requirements.json", projected)

    if numeric:
        submission = ("提交 results.json，顶层为一个 JSON 对象，键为下列成果 ID。"
                      "按每项规定提交单位、数据类型和数组顺序。")
    else:
        submission = "提交 submission.md，按成果 ID 分节，给出推导、研究判断的依据、结果及适用范围。"
    methods = "可以使用任何有物理依据的方法。"
    if not numeric:
        methods += "说明自行选用的假设和近似及其适用范围。"
    specs = ["# 提交规范", submission, methods]
    if numeric:
        specs.append("离线环境提供 Python、NumPy 和 SciPy。")
    specs.extend([f"- {row['id']}。{row['format']}" for row in projected])
    if harbor:
        specs.append("请离线作答，将 submission.md 写入 /logs/artifacts/ 目录。")
        instruction = "\n\n".join(sections + specs) + "\n"
        write_file(root / "task/instruction.md", instruction)
        public_instruction = problem / "instruction.md"
        public_instruction.unlink(missing_ok=True)
        public_instruction.hardlink_to(root / "task/instruction.md")
    else:
        write_file(problem / "submission_spec.md", "\n\n".join(specs) + "\n")
    check_public_materials(problem)


class MissingTargetDerivations(ValueError):
    """The partial derivation can be extended without replacing verified steps."""


def read_derivation(work: Path, graph, plan: dict, judgment_kind: str) -> list[dict] | dict:
    draft = read_json(work / DERIVATION)
    if isinstance(draft, dict) and "unsuitable" in draft:
        return _unsuitable(draft)
    if isinstance(draft, dict):
        draft.setdefault("errata", [])
    value = record(draft, "overview", "premise_checks", "judgments", "steps",
                   "deliverables", "conclusion", "limitations", "issues", "errata")
    issues = [_strings(row, "kind", "public_id", "source_locator", "problem", "correction")
              for row in array(value["issues"])]
    if any(row["kind"] not in ("source_mismatch", "missing_input", "scope_mismatch", "disclosure") for row in issues):
        raise ValueError("Unrecognized public material issue")
    for row in array(value["errata"]):
        erratum = record(row, "printed_locator", "printed", "corrected", "justification", "evidence")
        for field in ("printed_locator", "printed", "corrected", "justification"):
            text(erratum[field])
        evidence = [_strings(item, "source_locator", "check") for item in array(erratum["evidence"])]
        if (not evidence or any(item["source_locator"] == erratum["printed_locator"] for item in evidence)
                or erratum["printed"] == erratum["corrected"]):
            raise ValueError("Private errata require a correction and an independent source locator and check")
    if issues:
        return issues

    text(value["overview"])
    text(value["conclusion"])
    for limitation in array(value["limitations"]):
        text(limitation)
    premises = [_strings(row, "id", "source_locator", "verified")
                for row in array(value["premise_checks"])]
    if set(_ids([row["id"] for row in premises])) != {row["id"] for row in plan["inputs"]}:
        raise ValueError("Verify each public premise against the original evidence")
    judgments = [_strings(row, "id", "choice", "rationale", "applicability", "alternatives")
                 for row in array(value["judgments"])]
    if set(_ids([row["id"] for row in judgments])) != graph.ids_of(judgment_kind):
        raise ValueError("Cover exactly these research judgments: " + ", ".join(sorted(graph.ids_of(judgment_kind))))
    covered = set()
    known = graph.ids_of("result")
    for row in array(value["steps"]):
        step = record(row, "result_ids", "derivation", "source_locator")
        ids = _ids(step["result_ids"])
        if not ids or set(ids) - known:
            raise ValueError("Steps must reference known results")
        covered.update(ids)
        text(step["derivation"])
        text(step["source_locator"])
    if graph.targets - covered:
        raise MissingTargetDerivations(f"Missing target derivations: {sorted(graph.targets - covered)}")
    deliveries = [_strings(row, "id", "answer", "support") for row in array(value["deliverables"])]
    expected = {row["id"] for row in plan["objectives"]}
    if set(_ids([row["id"] for row in deliveries])) != expected:
        raise ValueError(f"Derive and answer each locked deliverable: {sorted(expected)}")
    return []


def check_answer(work: Path, plan: dict, reference_program: str | None = None) -> None:
    answer = text((work / "solution/answer.md").read_text(encoding="utf-8"))
    headings = set(re.findall(r"^## ([a-z][a-z0-9_]*)\s*$", answer, flags=re.M))
    missing = {row["id"] for row in plan["objectives"]} - headings
    if missing:
        raise ValueError(f"Missing exact answer headings for deliverables: {sorted(missing)}")

    if reference_program:
        program = work / "solution" / reference_program
        if program.is_symlink() or not program.is_file() or not program.stat().st_size:
            raise ValueError(f"Missing reference implementation: {reference_program}")
        try:
            compile(program.read_bytes(), reference_program, "exec")
        except SyntaxError as error:
            raise ValueError(f"Invalid reference implementation: {error}") from error


def check_cases(work: Path, plan: dict) -> None:
    items = array(record(read_json(work / CASES), "cases")["cases"])
    expected = {row["id"] for row in plan["objectives"]}
    kinds = set()
    for row in items:
        row = _strings(row, "kind", "description", "observable_evidence", "why", "requirement_id")
        kinds.add(row["kind"])
        if row["requirement_id"] not in expected:
            raise ValueError("Scoring cases must refer to a locked public deliverable")
    allowed = {"correct", "valid_alternative", "partial", "error"}
    if not (kinds <= allowed and (kinds & {"correct", "valid_alternative"}) and {"partial", "error"} <= kinds):
        raise ValueError("Expected positive cases (correct or valid_alternative) and negative cases (partial and error)")


def check_rubric(work: Path, plan: dict, method: str) -> dict:
    value = record(read_json(work / RUBRIC), "method", "criteria")
    if value["method"] != method:
        raise ValueError(f"Expected grading method {method}")
    criteria = array(value["criteria"])
    expected = {row["id"]: row for row in plan["objectives"]}
    if any(not isinstance(c, dict) or "id" not in c for c in criteria):
        raise ValueError("Every rubric criterion must be an object with an ID")
    ids = _ids([c["id"] for c in criteria])
    split = method == "scientific_rediscovery" and any("requirement_id" in c for c in criteria)
    if split:
        if {text(c.get("requirement_id")) for c in criteria} != expected.keys():
            raise ValueError("Cover each public requirement with at least one private criterion")
    elif set(ids) != expected.keys():
        raise ValueError("Use exactly one rubric criterion per public deliverable")
    fields = ("id", "points", "description", "evidence", "partial_credit", "alternatives")
    numeric = method == "numeric_rediscovery"
    total = 0
    for c in criteria:
        optional = ("probes",) if numeric and "probes" in c else ()
        if split:
            optional = ("requirement_id", "decision")
            if c.get("decision") == "binary":
                optional += ("pass_if", "fail_if", "public_anchor", "verification")
                anchor = text(c.get("public_anchor"))
                instruction = (work / "problem/instruction.md").read_text(encoding="utf-8")
                if len(anchor) < 4 or anchor not in instruction:
                    raise ValueError("Quote an exact observable or condition from problem/instruction.md")
                text(c.get("verification"))
                for name in ("pass_if", "fail_if"):
                    text(c.get(name))
                if c["pass_if"].strip() == c["fail_if"].strip():
                    raise ValueError("Supply distinct pass and fail conditions")
            elif c.get("decision") != "judgment":
                raise ValueError("Use binary or judgment for decision")
        record(c, *fields, *(("atol", "rtol", "role") if numeric else ()), *optional)
        points = c["points"]
        if type(points) is not int or points <= 0:
            raise ValueError("Rubric points must be positive integers")
        for field in ("description", "evidence", "partial_credit", "alternatives"):
            text(c[field])
        total += points
    if total != 100:
        raise ValueError(f"Rubric points must sum to 100; got {total}")
    if numeric:
        _check_numeric_criteria(criteria, read_json(work / "solution/reference/results.json"))
    return value


def _check_numeric_criteria(criteria, reference):
    discovery = 0
    for item in criteria:
        key = item["id"]
        value = reference[key]
        if item["role"] not in ("discovery", "evidence"):
            raise ValueError(f"Invalid numeric scoring role: {key}")
        if isinstance(value, str) and "probes" not in item and (item["atol"] != 0 or item["rtol"] != 0):
            raise ValueError(f"Exact labels require zero tolerance: {key}")
        try:
            ok = criterion_matches(value, value, item)
        except (ValueError, SyntaxError, ArithmeticError, RecursionError) as error:
            raise ValueError(f"Invalid numeric criterion {key}: {error}") from error
        if not ok:
            raise ValueError(f"Reference replay cannot satisfy its own criterion: {key}")
        if item["role"] == "discovery":
            discovery += item["points"]
    if discovery < 60:
        raise ValueError("At least 60 points must assess discovery")
