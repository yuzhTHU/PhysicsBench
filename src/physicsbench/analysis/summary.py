"""Normalize grading scores and summarize scores by solver configuration."""

from collections.abc import Iterable
from pathlib import Path
from statistics import fmean

from ..store import read_json
from ..tasks import finite

_AGENT_FIELDS = ("agent", "provider", "model", "reasoning_effort")
Agent = tuple[str, str, str, str]
Scores = dict[Agent, dict[str, list[float]]]


def agent_fields(agent: Agent) -> dict[str, str | None]:
    return {name: value or None for name, value in zip(_AGENT_FIELDS, agent, strict=True)}


def observations(reports: Iterable[dict]) -> Scores:
    """Collect normalized scores by solver configuration and task, keeping repeated runs."""
    scores: Scores = {}
    for index, report in enumerate(reports, 1):
        if not isinstance(report, dict):
            raise ValueError(f"Grading report {index} must be an object")
        solver = report.get("solver")
        if not solver and report.get("run_metadata_path"):
            solver = read_json(Path(report["run_metadata_path"]))
        if not isinstance(solver, dict):
            raise ValueError(f"Grading report {index} has no solver metadata")
        agent = tuple(solver.get(key) or "" for key in _AGENT_FIELDS)
        if any(not isinstance(value, str) for value in agent) or not agent[0] or not agent[2]:
            raise ValueError(f"Grading report {index} needs a solver agent and model")
        task = report.get("task_path")
        score, maximum = report.get("score"), report.get("max_score")
        if not isinstance(task, str) or not task.strip():
            raise ValueError(f"Grading report {index} needs a task_path")
        if not finite(score) or not finite(maximum) or not 0 <= score <= maximum or maximum == 0:
            raise ValueError(f"Grading report {index} needs 0 <= score <= max_score and a positive max_score")
        scores.setdefault(agent, {}).setdefault(task, []).append(score / maximum)
    return scores


def summarize(reports: Iterable[dict]) -> dict:
    """Calculate each configuration's mean score across observed tasks on a 0–100 scale."""
    results = []
    for agent, tasks in sorted(observations(reports).items()):
        results.append({**agent_fields(agent), "average_score": 100 * fmean(fmean(rows) for rows in tasks.values()),
                        "task_count": len(tasks), "run_count": sum(map(len, tasks.values()))})
    return {"agents": results, "score_scale": [0, 100]}
