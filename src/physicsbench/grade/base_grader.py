"""Grade each rubric criterion against a solver's archived submission."""

import argparse
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from ..collector.utils import positive_int
from ..core import TaskPath
from ..store import read_json
from ..tasks import finite
from ..validator._agent import copy_material, run_agent
from ..validator._grading import replay_bundled_lean, score_record
from ..validator._prompts import NUMBER, TEXT, array, object_schema

_DEFAULT_MODEL = "gpt-6.2-sol"
_DEFAULT_EFFORT = "high"
_DEFAULT_TIMEOUT = 1200
_EFFORTS = ("low", "medium", "high", "xhigh", "max", "ultra")
_SCHEMA = object_schema(criteria=array(object_schema(id=TEXT, score=NUMBER, comment=TEXT)))
_PROMPT = """
Grade the solver's submitted files against grading/rubric.json. Use the reference answer and
reference artifacts in solution/ to assess the submission. The run directory may also contain
logs and a final message. Evaluate the artifacts required for submission by the rubric.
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


class BaseGrader:
    def __init__(self, *, model: str = _DEFAULT_MODEL, reasoning_effort: str = _DEFAULT_EFFORT,
                 timeout: int = _DEFAULT_TIMEOUT, lean_project: Path | None = None):
        if reasoning_effort not in _EFFORTS or timeout < 1:
            raise ValueError("Use a supported reasoning effort and positive timeout")
        self.model, self.reasoning_effort, self.timeout = model, reasoning_effort, timeout
        self.lean_project = Path(lean_project).resolve() if lean_project is not None else None

    @staticmethod
    def get_parser() -> argparse.ArgumentParser:
        parser = argparse.ArgumentParser(add_help=False)
        parser.add_argument("--model", default=_DEFAULT_MODEL)
        parser.add_argument("--reasoning-effort", choices=_EFFORTS, default=_DEFAULT_EFFORT)
        parser.add_argument("--timeout", type=positive_int, default=_DEFAULT_TIMEOUT, help="Grading timeout in seconds")
        parser.add_argument("--lean-project", type=Path, help="Built PhysLean/Physlib Lake workspace")
        return parser

    def grade(self, task: TaskPath, run: Path) -> list[dict]:
        """Return scored criteria in the task rubric's order."""
        run = Path(run)
        answer = task / "solution"
        if not answer.exists():
            answer = task / "answer"
        rubric = read_json(task / "grading/rubric.json")["criteria"]
        points = {item["id"]: item["points"] for item in rubric}
        if not points or len(points) != len(rubric) or any(not finite(p) or p <= 0 for p in points.values()):
            raise ValueError("Expected a rubric with unique, positive-weight criteria")

        with TemporaryDirectory(prefix="physicsbench-grade-") as name:
            root = Path(name)
            work = root / "work"
            inputs = {"solution": answer, "grading": task / "grading", "run": run}
            for target, original in inputs.items():
                copy_material(original, work / target)
            submission = "run/submission" if (work / "run/submission").is_dir() else "run"
            project = self.lean_project or os.environ.get("PHYSICS_BENCH_LEAN_PROJECT") or Path(sys.prefix) / "physlib"
            env = {"PHYSICS_BENCH_LEAN_PROJECT": str(Path(project).resolve()),
                   "PATH": str(Path(sys.prefix) / "bin") + os.pathsep + os.environ.get("PATH", "")}
            lean = replay_bundled_lean(work, env, self.timeout, submission=submission)
            replay = score_record(work) if lean else None
            instructions = _LEAN_REPLAY if lean else _REPLAY.format(submission=submission)
            prompt = f"The submission directory is {submission}.\n\n" + _PROMPT + instructions
            log = root / "grade.jsonl"
            try:
                result = run_agent(work, prompt, _SCHEMA, log, model=self.model,
                                   reasoning_effort=self.reasoning_effort, timeout=self.timeout, env=env)
            except (OSError, RuntimeError) as error:
                diagnostic = log.read_text(errors="replace")[-1600:] if log.is_file() else str(error)
                raise RuntimeError(f"Codex grading failed. {diagnostic.strip()}") from error
            if replay is None:
                replay = score_record(work)
            return self._check_scores(result.get("criteria"), points, replay)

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
