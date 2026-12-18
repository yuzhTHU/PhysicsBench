"""Fit task difficulty and discrimination with published base-model ECI held fixed."""

import csv
import io
import re
from collections import defaultdict
from collections.abc import Iterable, Mapping
from pathlib import Path
from statistics import fmean
from urllib.request import urlopen

from ..tasks import finite
from .irt import DEFAULT_SCORE_NOISE, _concentration, _fit
from .summary import observations

EPOCH_ECI_CSV = "https://epoch.ai/data/eci_scores.csv"
_ECI_POINTS_PER_PRIOR_UNIT = 10


def load_eci_scores(csv_path: Path | None = None) -> dict[str, float]:
    """Read Model/eci columns from an Epoch CSV snapshot or the current public CSV."""
    if csv_path is not None:
        content = Path(csv_path).read_text(encoding="utf-8-sig")
    else:
        for attempt in range(2):
            try:
                with urlopen(EPOCH_ECI_CSV, timeout=15) as response:
                    content = response.read().decode("utf-8-sig")
                break
            except OSError as error:
                if attempt:
                    raise ValueError(f"Could not download Epoch ECI scores. Supply a local --eci-file. ({error})") from error

    reader = csv.DictReader(io.StringIO(content))
    columns = {name.strip().casefold(): name for name in reader.fieldnames or ()}
    if not {"model", "eci"} <= columns.keys():
        raise ValueError("ECI CSV must contain Model and eci columns")
    scores: dict[str, float] = {}
    for row in reader:
        name = (row[columns["model"]] or "").strip()
        value = (row[columns["eci"]] or "").strip()
        if not name or not value:
            continue
        try:
            eci = float(value)
        except ValueError as error:
            raise ValueError(f"Invalid ECI in CSV for {name!r}: {value!r}") from error
        if not finite(eci) or (name in scores and scores[name] != eci):
            raise ValueError(f"Invalid or conflicting ECI in CSV for {name!r}")
        scores[name] = eci
    if not scores:
        raise ValueError("ECI CSV contains no model scores")
    return scores


def _normalized_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.rsplit("/", 1)[-1].casefold())


def _match_models(models: Iterable[str], scores: Mapping[str, float],
                  aliases: Mapping[str, str]) -> dict[str, str]:
    normalized: dict[str, list[str]] = defaultdict(list)
    for name, eci in scores.items():
        if not isinstance(name, str) or not name.strip() or not finite(eci):
            raise ValueError(f"Invalid published ECI entry: {name!r}")
        normalized[_normalized_name(name)].append(name)
    matches = {}
    missing = []
    for model in sorted(set(models)):
        requested = aliases.get(model, model)
        if not isinstance(requested, str) or not requested.strip():
            raise ValueError(f"Invalid ECI model mapping for {model!r}")
        candidates = [requested] if requested in scores else normalized[_normalized_name(requested)]
        if len(candidates) == 1:
            matches[model] = candidates[0]
        elif candidates:
            raise ValueError(f"Ambiguous public ECI for {model!r}: {', '.join(sorted(candidates))}. Use --model-map.")
        else:
            missing.append(model if model == requested else f"{model} → {requested}")
    if missing:
        raise ValueError(f"No published ECI match for {', '.join(missing)}. Check --eci-file or --model-map.")
    return matches


def irt_fixed(reports: Iterable[dict], eci_scores: Mapping[str, float], *,
              model_map: Mapping[str, str] | None = None, eci_source: str | None = None,
              score_noise: float = DEFAULT_SCORE_NOISE) -> dict:
    """Fit EDI and slope on the published ECI scale, pooling by base model."""
    _concentration(score_noise)
    configs = observations(reports)
    if not configs:
        raise ValueError("Fixed-ECI IRT requires at least one grading report")
    if not isinstance(eci_scores, Mapping) or (model_map is not None and not isinstance(model_map, Mapping)):
        raise ValueError("Expected published ECI scores and model aliases as mappings")
    model_names = _match_models((agent[2] for agent in configs), eci_scores, model_map or {})

    scores: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    input_names: dict[str, set[str]] = defaultdict(set)
    for agent, tasks in configs.items():
        model = model_names[agent[2]]
        input_names[model].add(agent[2])
        for task, runs in tasks.items():
            scores[model][task].extend(runs)
    models = sorted(scores)
    task_rows: dict[str, list[tuple[int, float]]] = defaultdict(list)
    for index, model in enumerate(models):
        for task, runs in scores[model].items():
            task_rows[task].append((index, fmean(runs)))

    center = fmean(eci_scores[model] for model in models)
    unit = _ECI_POINTS_PER_PRIOR_UNIT
    anchors = [(eci_scores[model] - center) / unit for model in models]
    fitted_tasks = [task for task in sorted(task_rows)
                    if len({anchors[index] for index, _ in task_rows[task]}) >= 2]
    results = {task: {"task_path": task, "edi": None, "slope": None, "model_count": len(rows),
                      "distinct_eci_count": len({anchors[index] for index, _ in rows}),
                      "fit_status": "insufficient_distinct_eci"}
               for task, rows in sorted(task_rows.items())}
    if fitted_tasks:
        rows = [(model, index, score) for index, task in enumerate(fitted_tasks) for model, score in task_rows[task]]
        _, edi, slopes, _, _ = _fit(rows, len(models), len(fitted_tasks), fixed_eci=anchors, score_noise=score_noise)
        for task, difficulty, slope in zip(fitted_tasks, edi, slopes, strict=True):
            results[task].update(edi=float(center + unit * difficulty), slope=float(slope / unit), fit_status="fitted")

    return {"model": "fixed_eci_2pl_beta_map", "score_noise": score_noise,
            "scale": {"eci_source": eci_source or "supplied_eci_scores", "slope_unit": "per_eci_point"},
            "agents": [{"model": name, "eci": eci_scores[name], "input_models": sorted(input_names[name]),
                        "task_count": len(scores[name]), "run_count": sum(map(len, scores[name].values()))}
                       for name in models],
            "tasks": list(results.values())}
