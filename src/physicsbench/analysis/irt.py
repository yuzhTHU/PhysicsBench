"""Two- and four-parameter IRT fits with a Beta score likelihood."""

from collections import defaultdict
from collections.abc import Iterable, Iterator
from math import exp, isfinite, log
from statistics import fmean

from .summary import Agent, Scores, agent_fields, observations

DEFAULT_SCORE_NOISE = 0.1
_EPSILON = 0.001


def _concentration(score_noise: float) -> float:
    if not 0 < score_noise < 0.5:
        raise ValueError("Score noise must be positive and below 0.5")
    variance = 4 * score_noise**2
    concentration = 1 / variance - 1 if variance else float("inf")
    if not isfinite(concentration):
        raise ValueError("Score noise is too small for a numerical fit")
    return concentration


def _components(scores: Scores) -> Iterator[tuple[list[Agent], list[str]]]:
    agents_by_task: dict[str, set[Agent]] = defaultdict(set)
    for agent, tasks in scores.items():
        for task in tasks:
            agents_by_task[task].add(agent)
    remaining = set(scores)
    for start in sorted(scores):
        if start not in remaining:
            continue
        agents, tasks = {start}, set()
        remaining.remove(start)
        pending = [start]
        while pending:
            for task in scores[pending.pop()]:
                if task in tasks:
                    continue
                tasks.add(task)
                new_agents = agents_by_task[task] & remaining
                remaining.difference_update(new_agents)
                agents.update(new_agents)
                pending.extend(new_agents)
        yield sorted(agents), sorted(tasks)


def _fit(rows, n_agents: int, n_tasks: int, *, four_parameter: bool = False,
         score_noise: float = DEFAULT_SCORE_NOISE, fixed_eci=None):
    import numpy as np
    from scipy.optimize import minimize
    from scipy.special import betaln, digamma, expit, logit, softmax

    concentration = _concentration(score_noise)
    person, item, target = (np.asarray(column, dtype=dtype)
                            for column, dtype in zip(zip(*rows), (int, int, float), strict=True))
    target = np.clip(target, _EPSILON, 1 - _EPSILON)
    log_score, log_error = np.log(target), np.log1p(-target)

    fixed = None if fixed_eci is None else np.asarray(fixed_eci, dtype=float)
    n_capabilities = n_agents if fixed is None else 0
    n_locations = n_capabilities + n_tasks
    n_logistic = n_locations + n_tasks
    asymptote_prior = np.log(0.05 / 0.90)
    prior = np.zeros(n_logistic + (2 * n_tasks if four_parameter else 0))
    prior[n_logistic:] = asymptote_prior
    precision = np.r_[np.full(n_locations, 0.25), np.full(n_tasks, 4.0),
                      np.full(len(prior) - n_logistic, 1 / 1.5**2)]

    def parameters(values):
        capability = values[:n_capabilities] if fixed is None else fixed
        difficulty = values[n_capabilities:n_locations]
        slope = np.exp(values[n_locations:n_logistic])
        if four_parameter:
            # The three shares are the lower asymptote, attainable span, and ceiling shortfall.
            lower, span, shortfall = softmax(np.vstack((values[n_logistic:n_logistic + n_tasks],
                                                      np.zeros(n_tasks), values[n_logistic + n_tasks:])), axis=0)
        else:
            lower, span, shortfall = np.zeros(n_tasks), np.ones(n_tasks), np.zeros(n_tasks)
        return capability, difficulty, slope, lower, span, shortfall

    def objective(values):
        capability, difficulty, slope, lower, span, shortfall = parameters(values)
        z = slope[item] * (capability[person] - difficulty[item])
        logistic = expit(z)
        mean = lower[item] + span[item] * logistic
        bounded_mean = np.clip(mean, 1e-12, 1 - 1e-12)
        a, b = concentration * bounded_mean, concentration * (1 - bounded_mean)
        loss = np.sum(betaln(a, b) - (a - 1) * log_score - (b - 1) * log_error)
        d_mean = concentration * (digamma(a) - digamma(b) - log_score + log_error)
        d_mean = np.where(mean == bounded_mean, d_mean, 0)
        d_z = d_mean * span[item] * logistic * expit(-z)
        d_gap = d_z * slope[item]
        gradient = np.r_[np.bincount(person, weights=d_gap, minlength=n_agents)[:n_capabilities],
                         np.bincount(item, weights=-d_gap, minlength=n_tasks),
                         np.bincount(item, weights=d_z * z, minlength=n_tasks)]
        if four_parameter:
            gradient = np.r_[gradient,
                             np.bincount(item, weights=d_mean * lower[item] * (1 - mean), minlength=n_tasks),
                             np.bincount(item, weights=-d_mean * shortfall[item] * mean, minlength=n_tasks)]
        offset = values - prior
        penalty = precision * offset
        return loss + 0.5 * np.dot(offset, penalty), gradient + penalty

    initial = prior.copy()
    if fixed is None:
        agent_means = np.bincount(person, weights=target) / np.bincount(person)
        capability_guess = logit(agent_means)
        initial[:n_capabilities] = capability_guess - capability_guess.mean()
    else:
        capability_guess = fixed
    item_counts = np.bincount(item)
    item_means = np.bincount(item, weights=target) / item_counts
    initial[n_capabilities:n_locations] = (np.bincount(item, weights=capability_guess[person]) / item_counts
                                          - logit(item_means))

    bounds = [(None, None)] * n_locations + [(-3.0, 3.0)] * n_tasks + [(-12.0, 12.0)] * (len(prior) - n_logistic)
    fits = [minimize(objective, start, jac=True, method="L-BFGS-B", bounds=bounds,
                     options={"maxiter": 1200, "ftol": 1e-11})
            for start in (initial, prior)]
    converged = [fit for fit in fits if fit.success and np.isfinite(fit.fun)]
    if not converged:
        raise ValueError(f"IRT fit did not converge: {fits[0].message}")
    capability, difficulty, slope, lower, _, shortfall = parameters(min(converged, key=lambda fit: fit.fun).x)
    return capability, difficulty, slope, lower, 1 - shortfall


def _joint(reports: Iterable[dict], *, four_parameter: bool, score_noise: float) -> dict:
    scores = observations(reports)
    if not scores:
        raise ValueError("IRT requires at least one grading report")
    components, capabilities, difficulties = [], [], []
    for component, (agents, tasks) in enumerate(_components(scores), 1):
        task_ids = {task: index for index, task in enumerate(tasks)}
        rows = [(i, task_ids[task], fmean(runs)) for i, agent in enumerate(agents)
                for task, runs in sorted(scores[agent].items())]
        eci, edi, slopes, guesses, ceilings = _fit(rows, len(agents), len(tasks),
                                                   four_parameter=four_parameter, score_noise=score_noise)
        center, scale = fmean(eci), exp(fmean(log(slope) for slope in slopes))
        pair_counts: dict[str, int] = defaultdict(int)
        for agent in agents:
            for task in scores[agent]:
                pair_counts[task] += 1
        components.append({"component": component, "agent_count": len(agents), "task_count": len(tasks),
                           "pair_count": len(rows)})
        capabilities.extend({**agent_fields(agent), "eci": float((value - center) * scale), "component": component,
                             "task_count": len(scores[agent])}
                            for agent, value in zip(agents, eci, strict=True))
        for task, value, slope, guess, ceiling in zip(tasks, edi, slopes, guesses, ceilings, strict=True):
            item = {"task_path": task, "edi": float((value - center) * scale), "slope": float(slope / scale),
                    "component": component, "agent_count": pair_counts[task]}
            if four_parameter:
                item.update(g=float(guess), u=float(ceiling))
            difficulties.append(item)
    return {"model": "4pl_beta_map" if four_parameter else "2pl_beta_map", "score_noise": score_noise,
            "scale": {"mean_eci": 0, "geometric_mean_slope": 1, "comparable_within_component": True},
            "components": components, "agents": capabilities, "tasks": difficulties}


def irt(reports: Iterable[dict], *, score_noise: float = DEFAULT_SCORE_NOISE) -> dict:
    """Fit a joint 2PL model, using a local ability scale for each connected component."""
    return _joint(reports, four_parameter=False, score_noise=score_noise)


def irt_4pl(reports: Iterable[dict], *, score_noise: float = DEFAULT_SCORE_NOISE) -> dict:
    """Jointly fit ability and each task's difficulty, slope, guessing floor and score ceiling."""
    return _joint(reports, four_parameter=True, score_noise=score_noise)
