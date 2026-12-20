"""Check a predeclared theory cohort without counting absent submissions as hard items."""

from collections.abc import Iterable
from statistics import fmean

from .public_eci import irt_fixed


def check_difficulty(reports: Iterable[dict], tasks: list[str], models: list[str], **fit_options) -> dict:
    """Require one completed, gradable run for every planned task and solver."""
    if not tasks or len(tasks) != len(set(tasks)) or len(set(models)) != len(models) or len(models) < 3:
        raise ValueError("Specify distinct tasks and at least three distinct solver models")
    expected = {(task, model) for task in tasks for model in models}
    seen = set()
    valid = []
    invalid = []
    configurations = set()
    for report in reports:
        solver = report.get("solver", {})
        key = report.get("task_path"), solver.get("model")
        if key not in expected or key in seen:
            raise ValueError(f"Unexpected or repeated task/model pair: {key}")
        seen.add(key)
        metadata = report.get("metadata", {})
        if metadata.get("run_status") != "finished" or metadata.get("submission_ready") is not True:
            invalid.append({"task_path": key[0], "model": key[1], "status": metadata.get("run_status"),
                            "submission_ready": metadata.get("submission_ready")})
            continue
        configurations.add((solver.get("agent"), solver.get("reasoning_effort"), metadata.get("provider"),
                            metadata.get("model"), metadata.get("reasoning_effort")))
        valid.append(report)
    if len(configurations) > 1:
        raise ValueError("Use the same solver agent, effort and grading configuration throughout")
    missing = [{"task_path": task, "model": model} for task, model in sorted(expected - seen)]
    result = {"passed": False, "expected_runs": len(expected), "valid_runs": len(valid),
              "missing": missing, "invalid": invalid, "mean_edi": None, "above_175": []}
    if missing or invalid:
        return result
    fit = irt_fixed(valid, **fit_options)
    if len(fit["agents"]) != len(models) or len({row["eci"] for row in fit["agents"]}) < 3:
        raise ValueError("Require distinct base models and at least three distinct ECI anchors")
    mean = fmean(row["edi"] for row in fit["tasks"])
    hard = [row["task_path"] for row in fit["tasks"] if row["edi"] > 175]
    result.update(mean_edi=mean, above_175=hard, passed=mean > 160 and bool(hard), fit=fit)
    return result
