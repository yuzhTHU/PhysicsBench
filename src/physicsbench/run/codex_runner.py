"""Run Codex in a filesystem and network namespace containing only public task files."""

import argparse
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from shutil import copyfile, copytree, which
from tempfile import TemporaryDirectory
from time import monotonic

from ..collector.utils import positive_int
from ..core import TaskPath
from ..runner import invoke
from ..store import now, write_json
from ..tasks import files_in
from ._provider import DEFAULT_MODELS, make_provider
from .base_runner import BaseRunner

_RUNS = Path("benchmark/runs")
_EFFORTS = ("low", "medium", "high", "xhigh", "max", "ultra")
_DEFAULT_EFFORT = "high"
_DEFAULT_TIMEOUT = 3600
_DEFAULT_CALLS = 120
_PROMPT = """
Solve the physics benchmark task described in statement.md. Read submission_spec.md and the supplied
public materials. Work offline using local tools. Put all required deliverables directly in {submission},
using the names and formats in submission_spec.md. Use that directory as the submission root. Keep exploratory
files outside it. Summarize the result and any limitations in your final message.
"""


class CodexRunner(BaseRunner):
    def __init__(self, *, provider: str = "chatgpt", model: str | None = None,
                 reasoning_effort: str = _DEFAULT_EFFORT, timeout: int = _DEFAULT_TIMEOUT,
                 max_calls: int = _DEFAULT_CALLS, output: Path | None = None, lean_project: Path | None = None):
        if provider not in DEFAULT_MODELS:
            raise ValueError(f"Unsupported Codex provider: {provider}")
        if reasoning_effort not in _EFFORTS or timeout < 1 or max_calls < 1:
            raise ValueError("Use a supported reasoning effort and positive time and call limits")
        self.provider = provider
        self.model = model or DEFAULT_MODELS[provider]
        self.reasoning_effort, self.timeout, self.max_calls = reasoning_effort, timeout, max_calls
        self.output = Path(output) if output is not None else None
        self.lean_project = Path(lean_project).resolve() if lean_project is not None else None

    @staticmethod
    def get_parser() -> argparse.ArgumentParser:
        parser = argparse.ArgumentParser(add_help=False)
        parser.add_argument("--provider", choices=tuple(DEFAULT_MODELS), default="chatgpt")
        parser.add_argument("--model", help="Override the provider's default model")
        parser.add_argument("--reasoning-effort", choices=_EFFORTS, default=_DEFAULT_EFFORT)
        parser.add_argument("--timeout", type=positive_int, default=_DEFAULT_TIMEOUT, help="Wall-clock limit in seconds")
        parser.add_argument("--max-calls", type=positive_int, default=_DEFAULT_CALLS, help="Inference request limit")
        parser.add_argument("--lean-project", type=Path, metavar="DIR", help="Built PhysLean/Physlib Lake workspace")
        parser.add_argument("-o", "--output", type=Path, metavar="DIR",
                            help="Directory for the first run (additional stdin tasks get -2, -3, ...)")
        return parser

    def run(self, task: TaskPath) -> tuple[TaskPath, Path]:
        if not task.is_dir() or task.is_symlink():
            raise ValueError(f"Expected a task directory: {task}")
        problem = task / "problem"
        files_in(problem)
        for name in ("statement.md", "submission_spec.md"):
            if not (problem / name).is_file():
                raise ValueError(f"Missing problem/{name}")
        provider = make_provider(self.provider, self.model)
        lean_runtime = self._lean_runtime(problem / "submission_spec.md")
        started = datetime.now(timezone.utc)
        dest = self._output_directory(task, started)
        clock = monotonic()
        record = {"task_path": str(task.resolve()), "provider": self.provider, "model": self.model,
                  "reasoning_effort": self.reasoning_effort, "started": started.isoformat(),
                  "timeout": self.timeout, "max_calls": self.max_calls, "status": "error"}
        try:
            with TemporaryDirectory(prefix="pb-") as temporary:
                work = Path(temporary) / "work"
                copytree(problem, work, symlinks=True)
                files_in(work)
                with TemporaryDirectory(prefix="physicsbench-output-", dir=work) as scratch:
                    submission = Path(scratch) / "submission"
                    submission.mkdir()
                    final = Path(scratch) / "final.md"
                    prompt = _PROMPT.format(submission=submission.relative_to(work).as_posix())
                    if lean_runtime is not None:
                        prompt += "\nThe offline Lean executable and compiled libraries are available on PATH and LEAN_PATH."
                    record.update(invoke(work, dest, provider, "codex", prompt, self.timeout, self.max_calls,
                                         reasoning_effort=self.reasoning_effort,
                                         last_message=final.relative_to(work).as_posix(), lean_runtime=lean_runtime))
                    if Path(scratch).is_symlink():
                        raise ValueError("Expected a plain solver output directory")
                    files_in(submission)
                    copytree(submission, dest / "submission")
                    if final.is_file() and not final.is_symlink():
                        copyfile(final, dest / "final.md")
        except (OSError, ValueError) as error:
            record.update(status="error", error=str(error))
        finally:
            record.update(seconds=round(monotonic() - clock, 2), finished=now())
            write_json(dest / "run.json", record)
        if record["status"] == "error":
            raise RuntimeError(f"Codex run failed. See {dest / 'run.json'} and the run logs.")
        return task, dest

    def _lean_runtime(self, specification: Path) -> tuple[Path, list[Path]] | None:
        project = self.lean_project
        if project is None and ".lean" in specification.read_text(encoding="utf-8"):
            candidate = Path(os.environ.get("PHYSICS_BENCH_LEAN_PROJECT", Path(sys.prefix) / "physlib")).resolve()
            if (candidate / "lean-toolchain").is_file():
                project = candidate
        if project is None:
            return None
        if not (project / "lean-toolchain").is_file():
            raise ValueError(f"No Lean project at {project}")
        lake = which("lake") or str(Path(sys.prefix) / "bin/lake")
        env = {**os.environ, "PATH": str(Path(lake).parent) + os.pathsep + os.environ.get("PATH", "")}

        def lake_env(*args: str) -> str:
            return subprocess.check_output([lake, "env", *args], cwd=project, env=env, text=True, timeout=40).strip()

        prefix = Path(lake_env("lean", "--print-prefix")).resolve()
        libraries = []
        for value in lake_env("printenv", "LEAN_PATH").split(os.pathsep):
            if not value:
                continue
            path = (project / value).resolve()
            if path.is_dir() and path != prefix / "lib/lean":
                if not path.is_relative_to(project) or path.parts[-2:] != ("lib", "lean"):
                    raise ValueError(f"Expected a compiled Lean module directory inside {project}: {path}")
                libraries.append(path)
        return prefix, libraries

    def _output_directory(self, task: TaskPath, started: datetime) -> Path:
        timestamp = started.strftime("%Y%m%d%H%M%S")
        base = (self.output or _RUNS / f"{task.resolve().name}-{timestamp}").resolve()
        if base.is_relative_to(task.resolve()):
            raise ValueError("Run output must be outside the task directory")
        if self.output is not None:
            base.mkdir(parents=True)
            return base
        path = base
        suffix = 2
        while True:
            try:
                path.mkdir(parents=True)
                return path
            except FileExistsError:
                path = base.with_name(f"{base.name}-{suffix}")
                suffix += 1
