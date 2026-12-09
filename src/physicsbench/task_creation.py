"""Write and verify a standalone benchmark task with Codex CLI."""
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from .core.article import ArticleMetadata
from .runner import binary
from .store import PKG, read_json, sha, slug, write_json
from .tasks import files_in, finite

MAX_PROBLEM_BYTES = 1_000_000_000


def _codex(workdir: Path, target: Path, article: ArticleMetadata, prompt: str, model: str | None, timeout: int,
           *, constructor_context: str = ""):
    guide = (PKG / "guides/create_task.md").read_text(encoding="utf-8")
    sections = [
        guide,
        f"在当前工作目录内，只向 `{target.relative_to(workdir).as_posix()}` 写入题包和制题临时材料。"
        "题包发布给解题者以前，清理制题临时材料。",
    ]
    if constructor_context:
        sections.append(constructor_context)
    if prompt.strip():
        sections.append(f"用户的制题要求\n{prompt}")
    sections.append("文章元信息（JSON）\n" + json.dumps(article.to_dict(), ensure_ascii=False, indent=2))
    payload = "\n\n".join(sections)
    command = [
        str(binary("codex")), "--search", "-a", "never", "exec", "--cd", str(workdir),
        "--ignore-user-config", "--ephemeral", "--skip-git-repo-check", "--sandbox", "workspace-write",
        "--disable", "apps", "--disable", "browser_use", "--color", "never",
    ]
    if model:
        command.extend(["--model", model])
    try:
        # Codex also keeps its Linux sandbox mount registry under its temporary root.
        with tempfile.TemporaryDirectory(prefix="pb-codex-runtime-") as runtime:
            result = subprocess.run([*command, "-"], cwd=workdir, input=payload, capture_output=True,
                                    env=dict(os.environ, TMPDIR=runtime),
                                    encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired as error:
        raise ValueError(f"codex exec timed out after {timeout} seconds") from error
    if result.returncode:
        lines = result.stderr.strip().splitlines() or result.stdout.strip().splitlines()
        detail = lines[-1][:500] if lines else f"exit {result.returncode}"
        raise ValueError(f"codex exec failed: {detail}")
    if not target.is_dir():
        raise ValueError("codex exec did not create the task directory: " + result.stdout.strip()[-800:])


def _offline_python(script: str, args: list[str], mounts: list[tuple[Path, str]], timeout: int,
                    *, output: Path | None = None) -> subprocess.CompletedProcess:
    command = [
        str(binary("bwrap")), "--unshare-all", "--die-with-parent", "--clearenv",
        "--ro-bind", "/usr", "/usr", "--tmpfs", "/usr/local",
        "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib",
        "--symlink", "usr/lib64", "/lib64", "--dev", "/dev", "--proc", "/proc",
        "--tmpfs", "/tmp", "--setenv", "PATH", "/usr/bin", "--setenv", "LANG", "C.UTF-8",
        "--dir", "/submission",
    ]
    for path, mount in mounts:
        command += ["--ro-bind", str(path), mount]
    if output is not None:
        command += ["--bind", str(output), "/out"]
    command += ["--chdir", "/problem", "--", "/usr/bin/python3", "-B", script, *args]
    try:
        return subprocess.run(command, capture_output=True, encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired as error:
        raise ValueError(f"{Path(script).name} timed out after {timeout} seconds") from error


def _passed(result: subprocess.CompletedProcess, name: str):
    if result.returncode:
        detail = (result.stderr.strip() or result.stdout.strip() or f"exit {result.returncode}")[-600:]
        raise ValueError(f"{name} failed: {detail}")


def _score(answer: Path, problem: Path, submission: Path, maximum: int, timeout: int) -> float:
    with tempfile.TemporaryDirectory(prefix="pb-score-") as directory:
        output = Path(directory)
        mounts = [(problem, "/problem"), (answer, "/answer"), (submission, "/submission")]
        result = _offline_python("/answer/score_objective.py", ["/submission", "/out/score.json"],
                                 mounts, timeout, output=output)
        _passed(result, "objective scorer")
        report = output / "score.json"
        if report.is_symlink() or not report.is_file():
            raise ValueError("Objective scorer must write a regular score.json")
        payload = read_json(report)
        if not isinstance(payload, dict):
            raise ValueError("Objective score report must be a JSON object")
        total = payload.get("objective_total")
        if payload.get("objective_max") != maximum or not finite(total) or not 0 <= total <= maximum:
            raise ValueError("Objective score report disagrees with the rubric or has an invalid total")
        return total


def verify_task(task: Path, timeout: int) -> dict:
    """Validate the layout, then exercise the submitted verifier scripts offline."""
    files_in(task)
    problem, answer = task / "problem", task / "answer"
    problem_files = files_in(problem)
    if sum(path.stat().st_size for path in problem_files) > MAX_PROBLEM_BYTES:
        raise ValueError("problem/ exceeds the 1 GB limit (1,000,000,000 bytes)")
    for directory, name in (
        (problem, "problem.md"), (problem, "check_submission.py"),
        (answer, "answer.md"), (answer, "rubrics.md"), (answer, "verification.json"),
    ):
        path = directory / name
        if not path.is_file() or not path.read_text(encoding="utf-8").strip():
            raise ValueError(f"Missing or empty required file: {path.relative_to(task)}")

    record = read_json(answer / "verification.json")
    if not isinstance(record, dict):
        raise ValueError("answer/verification.json must be a JSON object")
    for field in ("source_check", "independent_check"):
        if not isinstance(record.get(field), str) or not record[field].strip():
            raise ValueError(f"Missing author evidence: {field}")
    objective, subjective = record.get("objective_points"), record.get("subjective_points")
    if type(objective) is not int or type(subjective) is not int or not 50 < objective < 100 or objective + subjective != 100:
        raise ValueError("Rubric must have >50 objective points and >0, <50 subjective points, summing to 100")

    reference = answer / "reference"
    ref_files = files_in(reference)
    if not ref_files:
        raise ValueError("answer/reference/ must contain a complete reference submission")

    def check(submission=None):
        mounts = [(problem, "/problem")]
        if submission is not None:
            mounts.append((submission, "/submission"))
        return _offline_python("/problem/check_submission.py", ["/submission"], mounts, timeout)

    _passed(check(reference), "public checker on reference submission")
    if check().returncode <= 0:
        raise ValueError("Public checker must reject an empty submission with a nonzero exit")
    checks = {"checker_accepts_reference": True, "checker_rejects_empty": True}

    scorer = answer / "score_objective.py"
    if scorer.exists():
        incorrect = answer / "incorrect"
        _passed(check(incorrect), "public checker on the structurally valid incorrect submission")
        ref_score = _score(answer, problem, reference, objective, timeout)
        wrong_score = _score(answer, problem, incorrect, objective, timeout)
        if ref_score != objective or wrong_score >= objective:
            raise ValueError("Objective scorer must give the reference full points and the incorrect submission fewer points")
        checks.update(objective_reference_score=ref_score, objective_incorrect_score=wrong_score)

    replay = answer / "reference_solution.py"
    if replay.exists():
        with tempfile.TemporaryDirectory(prefix="pb-replay-") as directory:
            output = Path(directory)
            mounts = [(problem, "/problem"), (replay, "/reference_solution.py")]
            result = _offline_python("/reference_solution.py", ["/problem", "/out"], mounts, timeout, output=output)
            _passed(result, "reference solution replay")
            replayed = files_in(output)
            _passed(check(output), "public checker on replayed submission")
            if scorer.exists():
                if _score(answer, problem, output, objective, timeout) != objective:
                    raise ValueError("Replayed submission must get full objective points")
            else:
                expected = {path.relative_to(reference): sha(path) for path in ref_files}
                actual = {path.relative_to(output): sha(path) for path in replayed}
                if actual != expected:
                    raise ValueError("Replayed submission differs from answer/reference/")
        checks["reference_replayed"] = True
    return dict(record, host_checks=checks)


def create_task(article: ArticleMetadata, prompt: str, workdir: Path, name: str,
                *, model: str | None = None, timeout: int = 900, check_timeout: int = 120,
                constructor_prompt: str = "", demo_task: Path | None = None) -> Path:
    if not prompt.strip() and not constructor_prompt.strip():
        raise ValueError("--prompt must not be empty")
    if timeout < 1 or check_timeout < 1:
        raise ValueError("Timeouts must be positive")
    workdir = workdir.resolve(strict=True)
    destination = workdir / slug(name)
    if os.path.lexists(destination):
        raise ValueError(f"Task directory already exists: {destination}")
    # Reserve this name while this invocation produces and verifies its task.
    reservation = destination.with_name(f".{destination.name}.physicsbench-creation")
    reservation.mkdir()
    try:
        with tempfile.TemporaryDirectory(prefix=".physicsbench-", dir=workdir) as staging:
            task = Path(staging) / destination.name
            context = constructor_prompt.strip()
            if demo_task is not None:
                files_in(demo_task)
                example = Path(staging) / ".authoring-demo"
                shutil.copytree(demo_task, example)
                context += (
                    f"\n\n阅读示例题包 `{example.relative_to(workdir).as_posix()}/` 的 problem/ 和 answer/。"
                    "参考其组织方式，当前题包的数据、结论和参考答案应来自当前研究成果。"
                )
            _codex(workdir, task, article, prompt, model, timeout, constructor_context=context)
            report = verify_task(task, check_timeout)
            write_json(task / "answer/verification.json", dict(report, source_id=article.id))
            if os.path.lexists(destination):
                raise ValueError(f"Task directory already exists: {destination}")
            task.rename(destination)
    finally:
        reservation.rmdir()
    return destination
