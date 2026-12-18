"""Replay numeric reference programs offline and freeze their reported observables."""

import subprocess
from pathlib import Path
from shutil import copyfile, copytree
from tempfile import TemporaryDirectory
from time import monotonic

from ..core.task_path import TaskPath
from ..runner import offline_workspace, science_bindings
from ..store import read_json, sha, write_json
from .construction_plan import CASES, DERIVATION, PUBLIC, RESEARCH, RUBRIC
from .numeric_grade import finite_number
from .staged_constructor import StagedConstructor


def _is_result(value):
    if isinstance(value, list):
        return bool(value) and all(_is_result(item) for item in value)
    return finite_number(value) or isinstance(value, str) and bool(value.strip())


def _replay(work: Path, program: Path, seconds: int) -> tuple[dict, dict]:
    """Use only the published problem and the reference script, with no inference or network."""
    with TemporaryDirectory(prefix="pb-replay-") as temporary:
        root = Path(temporary)
        copytree(work / "problem", root / "problem")
        copyfile(program, root / "reference.py")
        command = offline_workspace(root) + science_bindings() + [
            "--ro-bind", str(root / "problem"), "/work/problem",
            "--setenv", "OPENBLAS_NUM_THREADS", "1", "--setenv", "OMP_NUM_THREADS", "1",
            "--setenv", "LANG", "C.UTF-8", "--", "/runtime/bin/python3", "-I",
            "/work/reference.py", "/work/problem", "/work/results.json",
        ]
        start = monotonic()
        with (root / "replay.log").open("wb") as log:
            try:
                result = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=log, stderr=log, timeout=seconds)
            except subprocess.TimeoutExpired as error:
                raise ValueError(f"Reference replay exceeded {seconds} seconds") from error
        elapsed = round(monotonic() - start, 2)
        if result.returncode:
            with (root / "replay.log").open("rb") as log:
                log.seek(max(0, log.seek(0, 2) - 1800))
                diagnostic = log.read().decode(errors="replace").strip()
            raise ValueError(f"Offline reference replay failed: {diagnostic}")
        output = root / "results.json"
        if output.is_symlink() or not output.is_file() or output.stat().st_size > 2_000_000:
            raise ValueError("Reference program must write a regular results.json of at most 2 MB")
        values = read_json(output)
        if not isinstance(values, dict) or not values or not all(map(_is_result, values.values())):
            raise ValueError("Reference results must be finite observables, nonempty arrays, labels or expressions")
        return values, {"seconds": elapsed, "program_sha256": sha(program)}


class NumericRediscoveryConstructor(StagedConstructor):
    numeric = True
    method = "numeric_rediscovery"
    grader = "numeric_grade.py"
    reference_program: str
    rubric_guide = """
    Set method to "numeric_rediscovery". Each criterion additionally specifies role (discovery or evidence)
    and finite nonnegative atol and rtol (zero for exact labels). The reference differs only within scientifically
    justified tolerances. Allocate at least 60 points to discovery. For a declared expression output, use
    diverse probes (the optional probes list of objects mapping variable names to values) in its public domain.
    Do not use private probes to introduce a new public requirement or undisclosed precision.
    """

    @property
    def extra_files(self):
        return f"solution/{self.reference_program}", "solution/reference/results.json", "solution/reference/replay.json"

    @property
    def answer_guide(self):
        return (f"\nWrite solution/{self.reference_program}. It takes two positional arguments, the public problem "
                "directory and an output results.json path. Run with Python, NumPy and SciPy offline. Generate every "
                "public result key by computing the result from the given facts and assets. Do not hardcode the "
                "target outputs or read the paper or any private fit, implementation or frozen result. Fix random "
                "seeds where warranted. Report reproducibility and uncertainty in the answer. The host will replay "
                "this program in a fresh offline sandbox and create the immutable results.json. The program may export "
                "a supported arithmetic expression when that was requested in the public contract.\n")

    def _answer(self, work: Path, plan: dict) -> None:
        super()._answer(work, plan)
        program = work / "solution" / self.reference_program
        if not program.is_file() or program.stat().st_size == 0:
            raise ValueError(f"Missing reference implementation: {program.name}")
        values, report = _replay(work, program, min(self.timeout, 600))
        if values.keys() != {row["id"] for row in plan["objectives"]}:
            raise ValueError("Reference replay must produce exactly the public results.json keys")
        out = work / "solution/reference"
        write_json(out / "results.json", values)
        write_json(out / "replay.json", report)

    def build_dag(self, task: TaskPath) -> TaskPath:
        self._author_dag(task)
        return task

    def build_problem(self, task: TaskPath) -> TaskPath:
        val_root = task / "construct/validation/problem"
        return self._verify_and_optionally_revise(
            task,
            stage_key="problem",
            step_name="build_problem",
            val_root=val_root,
            task_artifacts=("problem", PUBLIC, RESEARCH),
            draft_paths=(PUBLIC,),
            author_fn=lambda directions="", seed_drafts=None: self._author_problem(
                task, directions=directions, seed_drafts=seed_drafts,
            ),
            check_fn=lambda attempt_dir: self.reviewer.check_problem(task, Path(attempt_dir)),
        )

    def build_solution(self, task: TaskPath) -> TaskPath:
        val_root = task / "construct/validation/solution"
        return self._verify_and_optionally_revise(
            task,
            stage_key="solution",
            step_name="build_solution",
            val_root=val_root,
            task_artifacts=("problem", "solution", DERIVATION),
            draft_paths=(DERIVATION, "solution/answer.md", f"solution/{self.reference_program}"),
            author_fn=lambda directions="", seed_drafts=None: self._author_solution(
                task, directions=directions, seed_drafts=seed_drafts,
            ),
            check_fn=lambda attempt_dir: [
                self.reviewer.check_solution_consistency(task, Path(attempt_dir) / "solution_consistency")
            ],
        )

    def build_grading(self, task: TaskPath) -> TaskPath:
        val_root = task / "construct/validation/grading"
        return self._verify_and_optionally_revise(
            task,
            stage_key="grading",
            step_name="build_grading",
            val_root=val_root,
            task_artifacts=("problem", "solution", "grading", CASES),
            draft_paths=(CASES, RUBRIC),
            author_fn=lambda directions="", seed_drafts=None: self._author_grading(
                task, directions=directions, seed_drafts=seed_drafts,
            ),
            check_fn=lambda attempt_dir: [
                self.reviewer.check_grading_correctness(task, Path(attempt_dir) / "grading_correctness")
            ],
        )
