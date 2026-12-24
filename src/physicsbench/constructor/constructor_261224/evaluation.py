"""Optional four-model experiment. ECI anchors and thresholds are historical constants."""
from concurrent.futures import ThreadPoolExecutor
import math
from statistics import mean

from ...store import write_json
from . import grading, prompts
from .pipeline import groups
from .sessions import Session, require

ECI = {prompts.LUNA: 157, prompts.SOL: 164, prompts.ASTRA: 169, prompts.HIGH: 175}


def sigmoid(x):
    z = math.exp(-abs(x))
    return 1 / (1 + z) if x >= 0 else z / (1 + z)


def fit(scores):
    """Fractional logistic fit with centered ability and an unpenalized intercept."""
    require(len(scores) == 4 and all(0 <= y <= 100 for y in scores), "Expected four model means")
    result = dict(means=scores, edi=None, slope=None, info=None, gap=scores[3]-scores[2], passed=False)
    if len(set(scores)) == 1:
        return dict(result, status="flat", slope=0, info=0)
    if sum(0 < y < 100 for y in scores) <= 1 and list(scores) in (sorted(scores), sorted(scores, reverse=True)):
        return dict(result, status="separated")
    x = [v - 166 for v in ECI.values()]
    y = [s / 100 for s in scores]
    a, b = 0.0, math.log(mean(y) / (1-mean(y)))
    for _ in range(80):
        s = t = u = h = k = 0.0
        for z, observed in zip(x, y, strict=True):
            p = sigmoid(a*z + b)
            w = p * (1-p)
            s += w
            t += w*z
            u += w*z*z
            h += observed-p
            k += z*(observed-p)
        det = s*u - t*t
        if det < 1e-12 or a > 3:
            return dict(result, status="unstable")
        a += (k*s-h*t) / det
        b += (h*u-k*t) / det
        if abs(h)+abs(k) < 1e-9:
            break
    else:
        return dict(result, status="unstable")
    if abs(a) < 1e-12:
        return dict(result, status="flat", slope=0, info=0)
    d = 166-b/a
    info = a * (sigmoid(a*(175-d))-sigmoid(a*(170-d))) / 5
    passed = 170 <= d <= 175 and a >= .15 and info >= .005 and result["gap"] >= 15
    return dict(result, status="fit", slope=a, edi=d, info=info, passed=passed)


def summarize(matrix):
    """matrix[question][model] holds replicate scores. Never pool initial and repeat trials."""
    items = {k: fit([mean(rows[m]) for m in ECI]) for k, rows in matrix.items()}
    overall = fit([mean(r["means"][i] for r in items.values()) for i in range(4)])
    return dict(items=items, overall=overall, separated=[k for k, r in items.items() if r["status"] == "separated"],
                in_band=[k for k, r in items.items() if r["edi"] is not None and 170 <= r["edi"] <= 175],
                passed=[k for k, r in items.items() if r["passed"]])


def select(items):
    valid = [k for k, v in items.items() if v["edi"] is not None and v["slope"] > 0]
    return sorted(valid, key=lambda k: items[k]["edi"], reverse=True)[:13]


def order(ids):
    # Stride 17 in the 39-question experiment. Avoid duplicates on multiples of 17.
    stride = 17 if math.gcd(17, len(ids)) == 1 else 1
    return [ids[(i*stride) % len(ids)] for i in range(len(ids))]


def measure(batch, ids, label, repeats):
    matrix = {k: {m: [] for m in ECI} for k in ids}
    blocks = list(groups(ids, 13))

    def solve(model):
        answers = []
        with Session(model, "medium", batch.agent.timeout, persistent=len(blocks) > 1) as solver:
            for i, keys in enumerate(blocks):
                inputs = {k: batch.dest[k] / "problem" for k in keys}
                rows = batch.call(f"{label}/{trial}/{model}/{i}-solve", keys, prompts.EXAM,
                                  session=solver, inputs=inputs)
                for row in rows.values():
                    require(isinstance(row.get("answer"), str), "Expected an answer or explicit blank")
                answers.append(rows)
        return answers

    for trial in range(1, repeats + 1):
        with ThreadPoolExecutor(max_workers=4) as pool:
            answers = dict(zip(ECI, pool.map(solve, ECI), strict=True))
        for model in ECI:
            for i, keys in enumerate(blocks):
                folder = f"{label}/{trial}/{model}/{i}-grade"
                context = {k: dict(statement=batch.data[k]["statement"], reference=batch.data[k]["answer"],
                                   criteria=batch.data[k]["rubric"]["criteria"],
                                   submission=answers[model][i][k]["answer"]) for k in keys}
                rows = batch.call(folder, keys, prompts.JUDGE + "\n读取 context.json。空白答卷给 00000。",
                                  context=context)
                reports = {k: grading.report(rows[k]) for k in keys}
                for k in keys:
                    score = reports[k]["score"]
                    require(context[k]["submission"].strip() or score == 0, "Nonzero score on a blank answer")
                    matrix[k][model].append(score)
                write_json(batch.root / folder / "scores.json", reports)
    write_json(batch.root / label / "matrix.json", matrix)
    return summarize(matrix)


def evaluate(batch):
    initial = measure(batch, order(batch.active()), "initial", 1)
    selected = select(initial["items"])
    result = dict(eci=ECI, initial=initial, selected=selected, confirmation=None)
    write_json(batch.root / "irt.json", result)
    if selected:
        result["confirmation"] = measure(batch, selected, "confirmation", 5)
        write_json(batch.root / "irt.json", result)
