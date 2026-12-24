"""Render task packages without exposing source provenance to readers."""
from pathlib import Path
import re

from ...core.public_materials import check_public_materials
from ...store import sha, write_file, write_json
from . import prompts
from .sessions import copy, fields, require


def index_papers(sources, output):
    try:
        from pypdf import PdfReader
        from pypdf.errors import PyPdfError
    except ImportError:
        return
    for path in [sources / "reference.pdf", *(sources / "supplements").glob("*.pdf")]:
        try:
            pages = (f"[page {i}]\n{p.extract_text()}" for i, p in enumerate(PdfReader(path).pages, 1))
            write_file(output / (path.stem + ".txt"), "\n\n".join(pages))
        except (PyPdfError, ValueError, KeyError):
            continue


def problem(task, row):
    fields(row, "statement")
    # Juxtaposition after a bracketed function is multiplication, not a Markdown link.
    statement = re.sub(r"((?:exp|log|ln|sin|cos|tan)\[[^\]\n]+\])\((?=[∑∏∫√Σ])",
                       r"\1 (", row["statement"].strip())
    write_file(task / "problem/statement.md", statement + "\n")
    write_file(task / "problem/submission_spec.md", prompts.PUBHEAD + "\n提交文件名为 submission.md。\n")
    check_public_materials(task / "problem")
    return statement


def rubric(row):
    fields(row, "alternative", "wrong")
    fields(row["criteria"], *prompts.WEIGHTS)
    require(row["criteria"].keys() == prompts.WEIGHTS.keys(), "Unexpected rubric dimension")
    return dict(rule=prompts.CRITERIA, criteria=[
        dict(id=k, points=w, description=row["criteria"][k]) for k, w in prompts.WEIGHTS.items()])


def publish(task, config, record):
    write_file(task / "solution/answer.md", record["answer"] + "\n")
    write_json(task / "grading/rubric.json", rubric(record["rubric"]))
    copy(Path(__file__).with_name("grade.py"), task / "grading/grade.py")
    write_json(task / "construct/workflow.json", {
        **config, "history": record["history"], "grading_check": "summary_only",
        "rubric_sha256": sha(task / "grading/rubric.json")})
    task.validate()
