"""Package the host artifact checks for use inside a staged author's offline workspace."""

import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from ..store import read_json, write_json
from . import construction_plan as plan
from . import research_graph


CHECKED_ARTIFACTS = {
    "research": plan.RESEARCH,
    "public": plan.PUBLIC,
    "derivation": plan.DERIVATION,
    "answer": "solution/answer.md",
    "cases": plan.CASES,
    "rubric": plan.RUBRIC,
}
CHECK_COMMAND = "/usr/bin/python3 -I /runtime/check-artifact.pyz"


def package_author_check(target: Path, config: dict) -> None:
    package = Path(__file__).resolve().parents[1]
    with ZipFile(target, "w") as archive:
        archive.writestr("__main__.py", "from physicsbench.constructor.author_checks import main\nraise SystemExit(main())\n")
        archive.writestr("stage.json", json.dumps(config))
        for module in ("physicsbench", "physicsbench/core", "physicsbench/constructor"):
            archive.writestr(f"{module}/__init__.py", "")
        for path in ("store.py", "core/dates.py", "core/research.py", "core/public_materials.py",
                     "constructor/research_graph.py", "constructor/construction_plan.py",
                     "constructor/numeric_grade.py", "constructor/author_checks.py"):
            archive.write(package / path, f"physicsbench/{path}")


def check(work: Path, config: dict) -> dict:
    stage = config["stage"]
    artifact = CHECKED_ARTIFACTS[stage]
    reply = {"ok": True, "artifact": artifact}
    try:
        if stage in ("research", "public", "derivation"):
            graph_type = getattr(research_graph, config["graph_type"])
            graph = plan.read_research(work, graph_type)
            if stage == "research":
                if isinstance(graph, dict):
                    reply["out_of_scope"] = graph["out_of_scope"]
                return reply
            if isinstance(graph, dict):
                raise ValueError("This stage requires an in-scope research graph")
            if stage == "public":
                sources = work / "sources"
                public = plan.read_public(work, graph, sources, config["measured"], numeric=config["numeric"])
                if "unsuitable" in public:
                    reply["unsuitable"] = public["unsuitable"]
                    return reply
                if config.get("judgment_kind") == "research_judgment":
                    plan.check_theory_brief(public)
                with TemporaryDirectory(prefix="pb-check-public-") as tmp:
                    plan.render_public(Path(tmp), public, config["material_dir"], config["numeric"], sources=sources,
                                       harbor=config.get("harbor", False))
                    write_json(Path(tmp) / plan.PUBLIC, public)
            else:
                outcome = plan.read_derivation(work, graph, read_json(work / plan.PUBLIC), config["judgment_kind"])
                if isinstance(outcome, dict):
                    reply["unsuitable"] = outcome["unsuitable"]
                elif outcome:
                    reply["reported_issues"] = len(outcome)
        else:
            public = {"objectives": read_json(work / plan.REQUIREMENTS)}
            if stage == "answer":
                plan.check_answer(work, public, config.get("reference_program"))
            elif stage == "cases":
                plan.check_cases(work, public)
            else:
                plan.check_rubric(work, public, config["method"])
    except json.JSONDecodeError as error:
        return {"ok": False, "artifact": artifact, "error": f"Invalid JSON: {error}"}
    except (KeyError, OSError, ValueError, TypeError) as error:
        return {"ok": False, "artifact": artifact, "error": str(error)}
    return reply


def main() -> int:
    with ZipFile(sys.argv[0]) as archive:
        config = json.loads(archive.read("stage.json"))
    result = check(Path.cwd(), config)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["ok"] else 1
