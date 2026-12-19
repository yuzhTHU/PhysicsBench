"""In-constructor quality checks, stage decisions, final acceptance review, and rejection auditing."""

import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from ..core.task_path import TaskPath
from ..store import read_json, write_file, write_json
from . import _review_prompts as prompts
from ._agent import copy_material, copy_nonempty_task, run_agent
from ._grading import check_cases, compare_scores, replay_bundled_lean, score_record

CheckScope = Literal[
    "Problem Clarity",
    "Problem Consistency",
    "Solution Consistency",
    "Grading Correctness",
]
StageDecision = Literal["ACCEPT", "REVISE", "DISCARD"]
FinalDecision = Literal["ACCEPT", "DISCARD"]
AuditDecision = Literal["UPHOLD", "OVERRULE"]

CHECKS_FILE = "construct/checks.json"
REBUTTALS_FILE = "construct/rejection_rebuttals.json"
REJECTION_AUDITS_FILE = "construct/validation/rejection_audits.json"
FINAL_DECISION_FILE = "construct/validation/final_decision.json"


@dataclass
class ValidationEvidence:
    scope: CheckScope
    findings: list[str]
    evidence_dir: Path


@contextmanager
def _staged(inputs: dict[str, Path]) -> Iterator[Path]:
    with tempfile.TemporaryDirectory(prefix="physicsbench-check-") as tmp:
        work = Path(tmp)
        for name, source in inputs.items():
            copy_material(source, work / name)
        yield work


def _index_sources_pdfs(sources: Path) -> None:
    if not sources.is_dir():
        return
    pdfs = [sources / "reference.pdf", *sorted((sources / "supplements").rglob("*.pdf"))] if (sources / "supplements").is_dir() else [sources / "reference.pdf"]
    for pdf in pdfs:
        if not pdf.is_file():
            continue
        indexed = pdf.with_name(pdf.stem + "-pages.txt")
        if indexed.is_file():
            continue
        try:
            result = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], check=True, capture_output=True,
                                    encoding="utf-8", errors="replace", timeout=30)
        except (OSError, subprocess.SubprocessError):
            continue
        pages = [f"[PDF page {number}]\n{page.strip()}"
                 for number, page in enumerate(result.stdout.replace("\x00", "").split("\f"), 1) if page.strip()]
        if pages:
            write_file(indexed, "\n\n".join(pages) + "\n")


def _evidence_location(citation: dict, inputs: dict[str, Path]) -> str:
    path = Path(citation["file"])
    start, end = citation["start_line"], citation["end_line"]
    if (not path.parts or path.is_absolute() or ".." in path.parts
            or type(start) is not int or type(end) is not int or not 1 <= start <= end):
        raise ValueError(f"Invalid validation evidence citation: {citation}")
    for name, original in inputs.items():
        if path.is_relative_to(name):
            material = original / path.relative_to(name)
            break
    else:
        raise ValueError(f"Validation evidence citation was not provided to the reviewer: {citation}")
    if not material.is_file() or end > len(material.read_text(encoding="utf-8").splitlines()):
        raise ValueError(f"Validation evidence citation does not resolve: {citation}")
    locator = f"L{start}" if start == end else f"L{start}-L{end}"
    return f"{path.as_posix()}:{locator}"


class TaskReviewer:
    """Execute migrated validation checks and decision/audit agents inside a constructor."""

    def __init__(self, *, model: str | None = None, provider: str | None = None,
                 reasoning_effort: str = "high", timeout: int = 1200,
                 grading_workers: int = 3, lean_project: Path | None = None):
        if timeout < 1 or grading_workers < 1:
            raise ValueError("Review timeout and grading worker count must be positive")
        self.model, self.provider = model, provider
        self.reasoning_effort, self.timeout = reasoning_effort, timeout
        self.grading_workers = grading_workers
        self.lean_project = Path(lean_project).resolve() if lean_project is not None else None

    def _call(self, work: Path, prompt: str, schema: dict, log: Path,
              *, env: dict[str, str] | None = None, read_only: bool = False) -> dict:
        return run_agent(work, prompt, schema, log, model=self.model, provider=self.provider,
                         reasoning_effort=self.reasoning_effort, timeout=self.timeout,
                         env=env, read_only=read_only)

    def _extract(self, inputs: dict[str, Path], output: Path, prompt: str) -> None:
        with _staged(inputs) as work:
            if "sources" in inputs:
                _index_sources_pdfs(work / "sources")
            result = self._call(work, prompt, prompts.EXTRACT_SCHEMA,
                                output.parent / "logs" / (output.stem + ".jsonl"))
        markdown = result["markdown"].strip()
        if not markdown:
            raise ValueError(f"Codex returned an empty evidence extraction for {output}")
        write_file(output, markdown + "\n")

    def _read_problem(self, problem: Path, output: Path) -> None:
        with _staged({"problem": problem}) as work:
            result = self._call(work, prompts.READ_PROBLEM, prompts.PROBLEM_READING_SCHEMA,
                                output.parent / "logs" / (output.stem + ".jsonl"), read_only=True)
        sections = []
        for key, heading in prompts.PROBLEM_READING_SECTIONS.items():
            content = result.get(key)
            if not isinstance(content, str) or not content.strip():
                raise ValueError(f"Codex omitted the {key} section of {output}")
            sections.append(f"## {heading}\n\n{content.strip()}")
        write_file(output, "\n\n".join(sections) + "\n")

    def _review(self, scope: CheckScope, directory: Path, prompt: str,
                inputs: dict[str, Path], *, citation_inputs: dict[str, Path] | None = None) -> ValidationEvidence:
        with _staged(inputs) as work:
            if "sources" in inputs:
                _index_sources_pdfs(work / "sources")
            result = self._call(work, prompt, prompts.REVIEW_SCHEMA, directory / "logs/review.jsonl")
        report = result["review"].strip()
        if not report:
            raise ValueError(f"Codex returned an empty review for {directory}")
        write_file(directory / "review.md", report + "\n")
        allowed_citations = inputs if citation_inputs is None else citation_inputs
        findings = []
        structured = []
        for item in result["findings"]:
            severity = item.get("severity", "blocking")
            area, risk, details = item["area"], item["risk"].strip(), item["details"].strip()
            locations = [_evidence_location(cite, allowed_citations) for cite in item["evidence"]]
            if (severity not in prompts.SEVERITIES or area not in prompts.AREAS
                    or not risk or not details or not locations):
                raise ValueError(f"An unsupported finding was returned for {directory}: {item}")
            text = f"[{severity}] {area}存在{risk}质量风险：{details}（证据：{'、'.join(locations)}）"
            findings.append(text)
            structured.append({
                "severity": severity, "area": area, "risk": risk,
                "details": details, "locations": locations, "text": text,
            })
        write_json(directory / "findings.json", findings)
        write_json(directory / "findings_detail.json", structured)
        return ValidationEvidence(scope, findings, directory)

    def check_problem_clarity(self, task: TaskPath, directory: Path) -> ValidationEvidence:
        """Compare three independent blind readings of problem/ against the intended contract."""
        directory.mkdir(parents=True, exist_ok=True)
        problem = task.artifact("problem")
        interpretations = [directory / f"reading_{index}.md" for index in range(1, 4)]
        with ThreadPoolExecutor(max_workers=len(interpretations)) as pool:
            readings = [pool.submit(self._read_problem, problem, output) for output in interpretations]
            for reading in readings:
                reading.result()
        inputs: dict[str, Path] = {"problem": problem}
        for candidate in ("construct/public.json", "construct/research.json", "solution/answer.md"):
            path = task.artifact(candidate)
            if path.is_file() and path.stat().st_size > 0:
                inputs[candidate] = path
        inputs.update({path.name: path for path in interpretations})
        return self._review("Problem Clarity", directory, prompts.REVIEW_PROBLEM_CLARITY, inputs)

    def check_problem_consistency(self, task: TaskPath, directory: Path) -> ValidationEvidence:
        """Check whether problem/ matches the original paper's primary research question and setup."""
        directory.mkdir(parents=True, exist_ok=True)
        source, candidate = directory / "source.md", directory / "problem.md"
        with ThreadPoolExecutor(max_workers=2) as pool:
            reads = (
                pool.submit(self._extract, {"sources": task / "sources"}, source, prompts.EXTRACT_SOURCE),
                pool.submit(self._extract, {"problem": task.artifact("problem")}, candidate, prompts.EXTRACT_PROBLEM),
            )
            for read in reads:
                read.result()
        citation_inputs = {"source.md": source, "problem.md": candidate}
        review_inputs = {**citation_inputs, "sources": task / "sources"}
        return self._review("Problem Consistency", directory, prompts.REVIEW_PROBLEM_CONSISTENCY,
                            review_inputs, citation_inputs=citation_inputs)

    def check_problem(self, task: TaskPath, attempt_dir: Path) -> list[ValidationEvidence]:
        """Run problem clarity and primary-question consistency checks in parallel."""
        attempt_dir.mkdir(parents=True, exist_ok=True)
        with ThreadPoolExecutor(max_workers=2) as pool:
            clarity_future = pool.submit(self.check_problem_clarity, task, attempt_dir / "problem_clarity")
            consistency_future = pool.submit(self.check_problem_consistency, task, attempt_dir / "problem_consistency")
            return [clarity_future.result(), consistency_future.result()]

    def check_solution_consistency(self, task: TaskPath, directory: Path) -> ValidationEvidence:
        """Check whether solution/ is consistent with the original paper's primary conclusions."""
        directory.mkdir(parents=True, exist_ok=True)
        source, candidate = directory / "source.md", directory / "solution.md"
        with ThreadPoolExecutor(max_workers=2) as pool:
            reads = (
                pool.submit(self._extract, {"sources": task / "sources"}, source, prompts.EXTRACT_SOURCE_CONCLUSIONS),
                pool.submit(self._extract, {"problem": task.artifact("problem"), "solution": task.artifact("solution")},
                            candidate, prompts.EXTRACT_SOLUTION),
            )
            for read in reads:
                read.result()
        citation_inputs = {"source.md": source, "solution.md": candidate}
        review_inputs = {**citation_inputs, "sources": task / "sources"}
        return self._review("Solution Consistency", directory, prompts.REVIEW_SOLUTION_CONSISTENCY,
                            review_inputs, citation_inputs=citation_inputs)

    def _score_case(self, task: TaskPath, directory: Path, key: str) -> dict:
        if read_json(task.artifact("grading/rubric.json")).get("method") in {"scientific_rediscovery", "numeric_rediscovery"}:
            from ..grade import BaseGrader

            report = BaseGrader(model=self.model, provider=self.provider, reasoning_effort=self.reasoning_effort,
                                timeout=self.timeout).grade_report(task, directory / "submissions" / key)
            record = {"status": "scored", "score_on_100": report["score"], "grade": report,
                      "analysis": "\n".join(item["comment"] for item in report["criteria"])}
            write_json(directory / "scores" / (key + ".json"), record)
            return record
        project = self.lean_project or os.environ.get("PHYSICS_BENCH_LEAN_PROJECT") or Path(sys.prefix) / "physlib"
        env = {"PHYSICS_BENCH_LEAN_PROJECT": str(Path(project).resolve()),
               "PATH": str(Path(sys.prefix) / "bin") + os.pathsep + os.environ.get("PATH", "")}
        inputs = {"submission": directory / "submissions" / key,
                  "solution": task.artifact("solution"), "grading": task.artifact("grading")}
        with _staged(inputs) as work:
            replayed = replay_bundled_lean(work, env, self.timeout)
            record = score_record(work) if replayed else None
            prompt = prompts.SCORE_LEAN_CASE if replayed else prompts.SCORE_CASE
            result = self._call(work, prompt, prompts.SCORE_SCHEMA, directory / "logs" / (key + "-score.jsonl"),
                                env=env)
            if record is None:
                record = score_record(work)
            record["analysis"] = result["analysis"]
        write_json(directory / "scores" / (key + ".json"), record)
        return record

    def check_grading_correctness(self, task: TaskPath, directory: Path) -> ValidationEvidence:
        """Check grading/'s ability to distinguish positive and negative submissions."""
        directory.mkdir(parents=True, exist_ok=True)
        submissions = directory / "submissions"
        with _staged({"sources": task / "sources", "problem": task.artifact("problem")}) as work:
            _index_sources_pdfs(work / "sources")
            generated = work / "submissions"
            generated.mkdir()
            expectations = self._call(work, prompts.GENERATE_CASES, prompts.EXPECTATIONS_SCHEMA,
                                      directory / "logs/generate_cases.jsonl")
            case_ids = check_cases(generated, expectations)
            copy_material(generated, submissions)
        expectations_file = directory / "expectations.json"
        write_json(expectations_file, expectations)

        with ThreadPoolExecutor(max_workers=self.grading_workers) as pool:
            pending = {key: pool.submit(self._score_case, task, directory, key) for key in case_ids}
            scores = {key: future.result() for key, future in pending.items()}
        checks_file = directory / "checks.json"
        write_json(checks_file, compare_scores(expectations, scores))
        return self._review("Grading Correctness", directory, prompts.REVIEW_GRADING,
                            {"expectations.json": expectations_file, "checks.json": checks_file,
                             "scores": directory / "scores", "submissions": submissions,
                             "grading": task.artifact("grading"), "solution": task.artifact("solution")})

    def decide_stage(self, task: TaskPath, stage_name: str, evidence: list[ValidationEvidence],
                     attempt_dir: Path, *, task_artifacts: tuple[str, ...] = ()) -> dict:
        """Ask a decision agent whether to ACCEPT, REVISE, or DISCARD the current stage."""
        summary = []
        for item in evidence:
            blocking_count = sum(1 for f in item.findings if f.startswith("[blocking]"))
            minor_count = sum(1 for f in item.findings if f.startswith("[minor]"))
            if blocking_count + minor_count < len(item.findings):
                blocking_count += len(item.findings) - blocking_count - minor_count
            summary.append({
                "scope": item.scope,
                "blocking_count": blocking_count,
                "minor_count": minor_count,
                "findings": item.findings,
                "evidence_dir": item.evidence_dir.name,
            })
        staged_inputs: dict[str, Path] = {item.evidence_dir.name: item.evidence_dir for item in evidence}
        for rel in task_artifacts:
            path = task.artifact(rel)
            if path.exists():
                if path.is_file() and path.stat().st_size == 0:
                    continue
                staged_inputs[rel] = path
        prompt = (prompts.DECIDE_STAGE.format(stage_name=stage_name)
                  + "\n\nStage check evidence JSON\n"
                  + json.dumps(summary, ensure_ascii=False, indent=2))
        log = attempt_dir / "logs/stage_decision.jsonl"
        with _staged(staged_inputs) as work:
            result = self._call(work, prompt, prompts.STAGE_DECISION_SCHEMA, log, read_only=True)
        decision, reason = result.get("decision"), result.get("reason")
        if decision not in prompts.STAGE_DECISIONS or not isinstance(reason, str) or not reason.strip():
            raise ValueError(f"Invalid stage decision for {stage_name}. See {log}")
        verdict = {"decision": decision, "reason": reason.strip()}
        write_json(attempt_dir / "decision.json", verdict)
        return verdict

    def decide_final_task(self, task: TaskPath) -> dict:
        """Ask a final review agent whether to ACCEPT or DISCARD the whole constructed TaskPath."""
        checks = read_stage_checks(task)
        remaining = collect_post_revision_issues(task)
        payload = {
            "post_revision_remaining_issues": remaining,
            "stage_checks": checks,
        }
        prompt = (prompts.DECIDE_FINAL_TASK
                  + "\n\nPost-reconstruction remaining issues and check summary JSON\n"
                  + json.dumps(payload, ensure_ascii=False, indent=2))
        log = task / "construct/validation/logs/final_decision.jsonl"
        with tempfile.TemporaryDirectory(prefix="physicsbench-final-review-") as tmp:
            work = Path(tmp)
            copy_nonempty_task(task, work)
            _index_sources_pdfs(work / "sources")
            result = self._call(work, prompt, prompts.FINAL_DECISION_SCHEMA, log, read_only=True)
        decision, reason = result.get("decision"), result.get("reason")
        if decision not in prompts.FINAL_DECISIONS or not isinstance(reason, str) or not reason.strip():
            raise ValueError(f"Invalid final task decision. See {log}")
        verdict = {"decision": decision, "reason": reason.strip(),
                   "post_revision_remaining_issues": remaining}
        write_json(task / FINAL_DECISION_FILE, verdict)
        return verdict

    def audit_rejection(self, task: TaskPath, step_name: str, rejection_msg: str) -> dict:
        """Audit a proposed rejection against the current TaskPath contents."""
        audits_path = task / REJECTION_AUDITS_FILE
        existing = read_json(audits_path) if audits_path.is_file() and audits_path.stat().st_size > 0 else []
        index = len(existing) + 1
        prompt = (prompts.AUDIT_REJECTION.format(step_name=step_name)
                  + f"\n\nProposed rejection from `{step_name}`:\n{rejection_msg}\n")
        log = task / f"construct/validation/logs/rejection_audit_{index}.jsonl"
        with tempfile.TemporaryDirectory(prefix="physicsbench-rejection-audit-") as tmp:
            work = Path(tmp)
            copy_nonempty_task(task, work)
            _index_sources_pdfs(work / "sources")
            result = self._call(work, prompt, prompts.REJECTION_AUDIT_SCHEMA, log, read_only=True)
        decision, reason = result.get("decision"), result.get("reason")
        if decision not in prompts.AUDIT_DECISIONS or not isinstance(reason, str) or not reason.strip():
            raise ValueError(f"Invalid rejection audit decision. See {log}")
        record = {"step": step_name, "rejection": rejection_msg,
                  "decision": decision, "reason": reason.strip()}
        existing.append(record)
        write_json(audits_path, existing)
        return record


def _serialize_evidence(task: TaskPath, evidence: list[ValidationEvidence]) -> list[dict]:
    return [
        {
            "scope": item.scope,
            "findings": list(item.findings),
            "evidence_dir": item.evidence_dir.relative_to(task).as_posix()
            if item.evidence_dir.is_relative_to(task) else str(item.evidence_dir),
        }
        for item in evidence
    ]


def read_stage_checks(task: TaskPath) -> dict:
    path = task / CHECKS_FILE
    if not path.is_file() or path.stat().st_size == 0:
        return {}
    data = read_json(path)
    return data if isinstance(data, dict) else {}


def record_stage_checks(
    task: TaskPath,
    stage_name: str,
    *,
    initial_evidence: list[ValidationEvidence],
    decision: str,
    decision_reason: str,
    revised: bool = False,
    post_revision_evidence: list[ValidationEvidence] | None = None,
) -> dict:
    checks = read_stage_checks(task)
    initial_serialized = _serialize_evidence(task, initial_evidence)
    post_serialized = (_serialize_evidence(task, post_revision_evidence)
                       if post_revision_evidence is not None else None)
    if revised and post_revision_evidence is not None:
        remaining = [finding for item in post_revision_evidence for finding in item.findings]
    else:
        remaining = []
    entry = {
        "stage": stage_name,
        "initial_checks": initial_serialized,
        "decision": decision,
        "decision_reason": decision_reason,
        "revised": revised,
        "post_revision_checks": post_serialized,
        "remaining_findings": remaining,
    }
    checks[stage_name] = entry
    write_json(task / CHECKS_FILE, checks)
    return entry


def collect_post_revision_issues(task: TaskPath) -> list[dict]:
    checks = read_stage_checks(task)
    issues = []
    for stage_name, entry in checks.items():
        if not isinstance(entry, dict) or not entry.get("revised"):
            continue
        for item in entry.get("post_revision_checks") or ():
            for finding in item.get("findings") or ():
                issues.append({
                    "stage": stage_name,
                    "scope": item.get("scope", stage_name),
                    "finding": finding,
                    "evidence_dir": item.get("evidence_dir", ""),
                })
    return issues


def read_rebuttals(task: TaskPath, step_name: str) -> list[dict]:
    path = task / REBUTTALS_FILE
    if not path.is_file() or path.stat().st_size == 0:
        return []
    data = read_json(path)
    if not isinstance(data, dict):
        return []
    items = data.get(step_name, [])
    return items if isinstance(items, list) else []


def record_rebuttal(task: TaskPath, step_name: str, rejection_msg: str, rebuttal_reason: str) -> None:
    path = task / REBUTTALS_FILE
    data = read_json(path) if path.is_file() and path.stat().st_size > 0 else {}
    if not isinstance(data, dict):
        data = {}
    entries = list(data.get(step_name, []))
    entries.append({"rejection": rejection_msg, "rebuttal": rebuttal_reason})
    data[step_name] = entries
    write_json(path, data)
