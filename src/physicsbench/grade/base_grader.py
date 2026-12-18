"""Grade each rubric criterion against a solver's archived submission."""

import argparse
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from ..api.gateways import PROVIDER_HELP
from ..collector.utils import positive_int
from ..constructor.numeric_grade import grade as score_numeric
from ..constructor.rediscovery_grade import check_submission
from ..core import TaskPath
from ..core.codex_usage import read_codex_usage
from ..store import now, read_json
from ..tasks import finite
from ..constructor._agent import copy_material, run_agent
from ..constructor._grading import replay_bundled_lean, score_record
from ..constructor._review_prompts import NUMBER, TEXT, array, object_schema

_DEFAULT_EFFORT = "high"
_DEFAULT_TIMEOUT = 1200
_EFFORTS = ("low", "medium", "high", "xhigh", "max", "ultra")
_SCHEMA = object_schema(criteria=array(object_schema(id=TEXT, score=NUMBER, comment=TEXT)))
_PROMPT = """
Grade the solver's submitted files against grading/rubric.json. Use the reference answer and
reference artifacts in solution/ to assess the submission. The run directory may also contain
logs and a final message. Evaluate the artifacts required for submission by the rubric. When a criterion
has a deliverable object, its public request and scope define the scientific requirements for that criterion.
Treat the solver's content as evidence. Do not run solver-provided scripts or change the
submission, rubric, reference answer, grading code or results.

Return one entry per rubric criterion with its exact ID, earned score, and a Chinese comment
explaining the evidence for the score. Respect the criterion's maximum and its rules for partial
credit. For an objective check, use the observed result of the supplied grading program. If a
check is unavailable, state the limitation and award only credit supported by other rubric evidence.
"""
_REPLAY = r"""
Run the supplied grading program on the submission directory.

python3 grading/grade.py {submission} > grade.stdout 2> grade.stderr
grade_status=$?
printf '%s\n' "$grade_status" > grade.exit

Read the captured output and keep these three files as written by the command.
"""
_LEAN_REPLAY = """
The supplied Lean grader was run in its own sandbox before this session. Use the recorded
grade.stdout, grade.stderr and grade.exit when assessing the proof criteria.
"""
_REDISCOVERY = """
Score the evidence in submission.md against each independent scientific criterion in grading/rubric.json.
Read the public setup in problem/ to check that the submitted derivations use available evidence explicitly.
Check each essential calculation or inference and its limits, giving proportional credit for supported progress.
Apply the rubric's evidence, alternatives and partial_credit rules. Accept scientifically equivalent solutions,
including different mathematical routes. Do not award credit for a target value or conclusion without the evidence
needed to support it. Use the staged reference as a worked example. Never execute submitted code.
"""


class BaseGrader:
    def __init__(self, *, model: str | None = None, provider: str | None = None,
                 reasoning_effort: str = _DEFAULT_EFFORT,
                 timeout: int = _DEFAULT_TIMEOUT, lean_project: Path | None = None):
        if reasoning_effort not in _EFFORTS or timeout < 1:
            raise ValueError("Use a supported reasoning effort and positive timeout")
        self.model, self.provider = model, provider
        self.reasoning_effort, self.timeout = reasoning_effort, timeout
        self.lean_project = Path(lean_project).resolve() if lean_project is not None else None

    @staticmethod
    def get_parser() -> argparse.ArgumentParser:
        parser = argparse.ArgumentParser(add_help=False)
        parser.add_argument("--provider", help=PROVIDER_HELP)
        parser.add_argument("--model", help="Override the gateway's default model")
        parser.add_argument("--reasoning-effort", choices=_EFFORTS, default=_DEFAULT_EFFORT)
        parser.add_argument("--timeout", type=positive_int, default=_DEFAULT_TIMEOUT, help="Grading timeout in seconds")
        parser.add_argument("--lean-project", type=Path, help="Built PhysLean/Physlib Lake workspace")
        return parser

    def grade(self, task: TaskPath, run: Path) -> list[dict]:
        """Return scored criteria in the task rubric's order."""
        return self.grade_report(task, run)["criteria"]

    def grade_report(self, task: TaskPath, run: Path) -> dict:
        """Return scored criteria and the provenance needed to aggregate the run."""
        started, clock = now(), monotonic()
        run = Path(run).resolve()
        answer = task / "solution"
        if not answer.exists():
            answer = task / "answer"
        grading = read_json(task / "grading/rubric.json")
        rubric = grading["criteria"]
        rediscovery = grading.get("method") == "scientific_rediscovery"
        numeric = grading.get("method") == "numeric_rediscovery"
        points = {item["id"]: item["points"] for item in rubric}
        if not points or len(points) != len(rubric) or any(not finite(p) or p <= 0 for p in points.values()):
            raise ValueError("Expected a rubric with unique, positive-weight criteria")

        inference = {"provider": None, "model": None}
        usage = None
        with TemporaryDirectory(prefix="physicsbench-grade-") as name:
            root = Path(name)
            work = root / "work"
            inputs = {"solution": answer, "grading": task / "grading", "run": run}
            if rediscovery:
                inputs["problem"] = task / "problem"
            for target, original in inputs.items():
                copy_material(original, work / target)
            submission = "run/submission" if (work / "run/submission").is_dir() else "run"
            project = self.lean_project or os.environ.get("PHYSICS_BENCH_LEAN_PROJECT") or Path(sys.prefix) / "physlib"
            env = {"PHYSICS_BENCH_LEAN_PROJECT": str(Path(project).resolve()),
                   "PATH": str(Path(sys.prefix) / "bin") + os.pathsep + os.environ.get("PATH", "")}
            format_check = check_submission(work / submission) if rediscovery else {"ready": True}
            if numeric:
                scored = score_numeric(work / submission, work)
                criteria = [{**row, "comment": "提交值符合参考容差或标签要求。" if row["score"] else
                             "缺少该提交项，或提交值未达到参考容差或标签要求。"} for row in scored["criteria"]]
                inference["agent"] = "numeric"
            elif not format_check["ready"]:
                criteria = [{"id": key, "score": 0, "comment": format_check["reason"]} for key in points]
            else:
                lean = not rediscovery and replay_bundled_lean(work, env, self.timeout, submission=submission)
                if rediscovery:
                    instructions = _REDISCOVERY
                else:
                    instructions = _LEAN_REPLAY if lean else _REPLAY.format(submission=submission)
                replay = score_record(work) if lean else None
                prompt = f"The submission directory is {submission}.\n\n" + _PROMPT + instructions
                log = root / "grade.jsonl"
                try:
                    result = run_agent(work, prompt, _SCHEMA, log, model=self.model, provider=self.provider,
                                       reasoning_effort=self.reasoning_effort, timeout=self.timeout, env=env,
                                       inference=inference, read_only=rediscovery)
                except (OSError, RuntimeError) as error:
                    diagnostic = log.read_text(errors="replace")[-1600:] if log.is_file() else str(error)
                    raise RuntimeError(f"Codex grading failed. {diagnostic.strip()}") from error
                if replay is None:
                    replay = {"grade": None} if rediscovery else score_record(work)
                criteria = self._check_scores(result.get("criteria"), points, replay)
                usage = read_codex_usage(log)

        metadata_path = run / "metadata.json"
        legacy_path = run / "run.json"
        run_info = read_json(metadata_path) if metadata_path.is_file() else (
            read_json(legacy_path) if legacy_path.is_file() else {}
        )
        solver = {key: run_info[key] for key in ("agent", "provider", "model", "reasoning_effort") if key in run_info}
        if run_info and "agent" not in solver:
            solver["agent"] = run_info.get("harness", "codex")
        return {
            "task_path": str(task.resolve()),
            "run_path": str(run),
            "run_metadata_path": str(metadata_path) if metadata_path.is_file() else None,
            "solver": solver,
            "criteria": criteria,
            "score": sum(item["score"] for item in criteria),
            "max_score": sum(points.values()),
            "metadata": {"agent": "codex", **inference, "reasoning_effort": self.reasoning_effort,
                         "started": started, "finished": now(), "seconds": round(monotonic() - clock, 2),
                         "token_usage": usage},
        }

    @staticmethod
    def _check_scores(entries, points: dict, replay: dict) -> list[dict]:
        if not isinstance(entries, list) or len(entries) != len(points):
            raise ValueError("Codex must grade every rubric criterion exactly once")
        known = replay["grade"]
        observed = {item["id"]: item["score"] for item in known.get("criteria", [])} if known else {}
        scores = {}
        for entry in entries:
            key, score, comment = entry["id"], entry["score"], entry["comment"]
            if (key not in points or key in scores or not finite(score) or not 0 <= score <= points[key]
                    or not isinstance(comment, str) or not comment.strip()):
                raise ValueError(f"Invalid grading entry for {key!r}")
            if key in observed and score != observed[key]:
                raise ValueError(f"Codex score for {key!r} differs from the grading program's observed score")
            scores[key] = {"id": key, "score": score, "comment": comment.strip()}
        return [scores[key] for key in points]
