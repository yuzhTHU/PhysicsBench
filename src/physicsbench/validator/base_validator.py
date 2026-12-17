"""Collect task validation evidence and reach an overall decision."""

import argparse
import json
import os
import sys
import tempfile
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, TypedDict, get_args

from ..api.gateways import PROVIDER_HELP
from ..collector.utils import positive_int
from ..core import TaskPath
from ..store import read_json, write_file, write_json
from . import _prompts as prompts
from ._agent import copy_material, run_agent
from ._grading import check_cases, compare_scores, replay_bundled_lean, score_record

ValidationScope = Literal["Source Faithfulness", "Grading Correctness", "Problem Clarity"]
ValidationDecision = Literal["ACCEPT", "REVISE", "DISCARD"]
_DECISION_SCHEMA = prompts.object_schema(
    decision={"type": "string", "enum": list(get_args(ValidationDecision))}, reason=prompts.TEXT,
)
_DEFAULT_OUTPUT = Path("benchmark/validation")
_DEFAULT_EFFORT = "high"
_DEFAULT_TIMEOUT = 1200
_DEFAULT_GRADING_WORKERS = 3


@dataclass
class ValidationEvidence:
    scope: ValidationScope
    findings: list[str]
    evidence_dir: Path


class ValidationResult(TypedDict):
    decision: ValidationDecision
    reason: str
    run_dir: Path


@contextmanager
def _staged(inputs: dict[str, Path]) -> Iterator[Path]:
    with tempfile.TemporaryDirectory(prefix="physicsbench-validation-") as tmp:
        work = Path(tmp)
        for name, source in inputs.items():
            copy_material(source, work / name)
        yield work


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


class BaseValidator:
    """Run the independent validation scopes and synthesize a task decision."""

    def __init__(self, *, output: Path = _DEFAULT_OUTPUT, model: str | None = None, provider: str | None = None,
                 reasoning_effort: str = _DEFAULT_EFFORT, timeout: int = _DEFAULT_TIMEOUT,
                 grading_workers: int = _DEFAULT_GRADING_WORKERS, lean_project: Path | None = None):
        if timeout < 1 or grading_workers < 1:
            raise ValueError("Validation timeout and grading worker count must be positive")
        self.output = Path(output).resolve()
        self.provider, self.model = provider, model
        self.reasoning_effort, self.timeout = reasoning_effort, timeout
        self.grading_workers = grading_workers
        self.lean_project = Path(lean_project).resolve() if lean_project is not None else None

    @staticmethod
    def get_parser(*, output_flags: tuple[str, ...] = ("-o", "--output", "--validation-root")) -> argparse.ArgumentParser:
        parser = argparse.ArgumentParser(add_help=False)
        parser.add_argument(*output_flags, dest="output", type=Path, metavar="DIR", default=_DEFAULT_OUTPUT,
                            help="Parent directory for task validation artifacts")
        parser.add_argument("--provider", help=PROVIDER_HELP)
        parser.add_argument("--model", help="Override the gateway's default model")
        parser.add_argument("--reasoning-effort", choices=("low", "medium", "high", "xhigh", "max", "ultra"),
                            default=_DEFAULT_EFFORT)
        parser.add_argument("--timeout", type=positive_int, default=_DEFAULT_TIMEOUT,
                            help="Timeout in seconds per Codex session")
        parser.add_argument("--grading-workers", type=positive_int, default=_DEFAULT_GRADING_WORKERS,
                            help="Maximum number of independent scoring sessions in parallel")
        parser.add_argument("--lean-project", type=Path, help="Built PhysLean/Physlib Lake workspace")
        return parser

    def collect_validation_evidence(self, task: TaskPath) -> list[ValidationEvidence]:
        run = self._new_run(task)
        checks = (self.validate_source_faithfulness, self.validate_grading_correctness, self.evaluate_problem_clarity)
        with ThreadPoolExecutor(max_workers=len(checks)) as pool:
            pending = [pool.submit(check, task, run=run) for check in checks]
            return [result.result() for result in pending]

    def validate(self, task: TaskPath) -> ValidationResult:
        """Collect evidence and save the independent final decision in the run directory."""
        evidence = self.collect_validation_evidence(task)
        if not evidence:
            raise ValueError("Expected validation evidence for a final decision")
        run_dir = evidence[0].evidence_dir.parent
        if any(item.evidence_dir.parent != run_dir for item in evidence):
            raise ValueError("Validation evidence must belong to one run directory")

        summary = [{"scope": item.scope, "findings": item.findings, "evidence_dir": item.evidence_dir.name}
                   for item in evidence]
        prompt = prompts.DECIDE_TASK + "\n\nValidation evidence JSON\n" + json.dumps(summary, ensure_ascii=False, indent=2)
        with _staged({item.evidence_dir.name: item.evidence_dir for item in evidence}) as work:
            result = self._call(work, prompt, _DECISION_SCHEMA, run_dir / "logs/decision.jsonl")
        decision, reason = result.get("decision"), result.get("reason")
        if decision not in get_args(ValidationDecision) or not isinstance(reason, str) or not reason.strip():
            raise ValueError(f"Invalid final validation decision. See {run_dir / 'logs/decision.jsonl'}")
        verdict: ValidationResult = {"decision": decision, "reason": reason.strip(), "run_dir": run_dir}
        write_json(run_dir / "decision.json", {**verdict, "run_dir": str(run_dir)})
        return verdict

    def validate_source_faithfulness(self, task: TaskPath, *, run: Path | None = None) -> ValidationEvidence:
        directory = self._scope_dir(task, run, "source_faithfulness")
        source, candidate = directory / "source.md", directory / "task.md"
        with ThreadPoolExecutor(max_workers=2) as pool:
            reads = (
                pool.submit(self._extract, {"sources": task / "sources"}, source, prompts.EXTRACT_SOURCE),
                pool.submit(self._extract, {"problem": task / "problem", "solution/answer.md": task / "solution/answer.md"},
                            candidate, prompts.EXTRACT_TASK),
            )
            for read in reads:
                read.result()
        return self._review("Source Faithfulness", directory, prompts.REVIEW_SOURCE,
                            {"source.md": source, "task.md": candidate})

    def validate_grading_correctness(self, task: TaskPath, *, run: Path | None = None) -> ValidationEvidence:
        directory = self._scope_dir(task, run, "grading_correctness")
        submissions = directory / "submissions"
        with _staged({"sources": task / "sources", "problem": task / "problem"}) as work:
            generated = work / "submissions"
            generated.mkdir()
            expectations = self._call(work, prompts.GENERATE_CASES, prompts.EXPECTATIONS_SCHEMA,
                                      directory / "logs/generate_cases.jsonl")
            case_ids = check_cases(generated, expectations)
            copy_material(generated, submissions)
        expectations_file = directory / "expectations.json"
        write_json(expectations_file, expectations)

        with ThreadPoolExecutor(max_workers=self.grading_workers) as pool:
            pending = {key: pool.submit(self._score, task, directory, key) for key in case_ids}
            scores = {key: future.result() for key, future in pending.items()}
        checks_file = directory / "checks.json"
        write_json(checks_file, compare_scores(expectations, scores))
        return self._review("Grading Correctness", directory, prompts.REVIEW_GRADING,
                            {"expectations.json": expectations_file, "checks.json": checks_file,
                             "scores": directory / "scores", "submissions": submissions,
                             "grading": task / "grading", "solution": task / "solution"})

    def evaluate_problem_clarity(self, task: TaskPath, *, run: Path | None = None) -> ValidationEvidence:
        """Compare three independent readings of the public problem against the reference answer."""
        directory = self._scope_dir(task, run, "problem_clarity")
        problem = task / "problem"
        interpretations = [directory / f"reading_{index}.md" for index in range(1, 4)]
        with ThreadPoolExecutor(max_workers=len(interpretations)) as pool:
            readings = [pool.submit(self._read_problem, problem, output) for output in interpretations]
            for reading in readings:
                reading.result()
        inputs = {"problem": problem, "solution/answer.md": task / "solution/answer.md",
                  **{path.name: path for path in interpretations}}
        return self._review("Problem Clarity", directory, prompts.REVIEW_PROBLEM_CLARITY, inputs)

    def _new_run(self, task: TaskPath) -> Path:
        if task.is_symlink() or not task.is_dir():
            raise ValueError(f"Expected a task directory: {task}")
        if self.output.is_relative_to(task.resolve()):
            raise ValueError("Validation output must be outside the task directory")
        parent = self.output / task.resolve().name
        if parent.is_symlink():
            raise ValueError(f"Expected a plain validation output directory: {parent}")
        parent.mkdir(parents=True, exist_ok=True)
        return Path(tempfile.mkdtemp(prefix="run-", dir=parent))

    def _scope_dir(self, task: TaskPath, run: Path | None, name: str) -> Path:
        directory = (run if run is not None else self._new_run(task)) / name
        directory.mkdir()
        return directory

    def _call(self, work: Path, prompt: str, schema: dict, log: Path,
              *, env: dict[str, str] | None = None, read_only: bool = False) -> dict:
        return run_agent(work, prompt, schema, log, model=self.model, provider=self.provider, reasoning_effort=self.reasoning_effort,
                         timeout=self.timeout, env=env, read_only=read_only)

    def _extract(self, inputs: dict[str, Path], output: Path, prompt: str) -> None:
        with _staged(inputs) as work:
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

    def _score(self, task: TaskPath, directory: Path, key: str) -> dict:
        if read_json(task / "grading/rubric.json").get("method") in {"scientific_rediscovery", "numeric_rediscovery"}:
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
                  "solution": task / "solution", "grading": task / "grading"}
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

    def _review(self, scope: ValidationScope, directory: Path, prompt: str,
                inputs: dict[str, Path]) -> ValidationEvidence:
        with _staged(inputs) as work:
            result = self._call(work, prompt, prompts.REVIEW_SCHEMA, directory / "logs/review.jsonl")
        report = result["review"].strip()
        if not report:
            raise ValueError(f"Codex returned an empty review for {directory}")
        write_file(directory / "review.md", report + "\n")
        findings = []
        for item in result["findings"]:
            area, risk, details = item["area"], item["risk"].strip(), item["details"].strip()
            locations = [_evidence_location(cite, inputs) for cite in item["evidence"]]
            if area not in prompts.AREAS or not risk or not details or not locations:
                raise ValueError(f"An unsupported finding was returned for {directory}: {item}")
            findings.append(f"{area}存在{risk}质量风险：{details}（证据：{'、'.join(locations)}）")
        write_json(directory / "findings.json", findings)
        return ValidationEvidence(scope, findings, directory)
