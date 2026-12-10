"""Validate public submission formats and evaluate a declared response function."""
import argparse
import ast
import bisect
import csv
import json
import math
import operator
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG = json.loads((HERE / "experiment.json").read_text())
SCHEMA = json.loads((HERE / "submission_schema.json").read_text())


def real(x):
    if isinstance(x, bool) or not math.isfinite(float(x)):
        raise ValueError("Expected a finite real number")
    return float(x)


def table(path, fields):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if sorted(reader.fieldnames or []) != sorted(fields):
            raise ValueError(f"{path.name}: unexpected columns")
        rows = list(reader)
    if any(None in row or None in row.values() for row in rows):
        raise ValueError(f"{path.name}: malformed row")
    return rows


def prose(path):
    value = path.read_text(encoding="utf-8-sig").strip()
    if not value:
        raise ValueError(f"{path.name} is empty")
    return value


def initial(folder):
    params = json.loads((folder / "initial.json").read_text())
    if set(params) != set(SCHEMA["initial.json"]):
        raise ValueError("Unexpected initial parameter fields")
    rows = table(folder / "envelope.csv", SCHEMA["envelope.csv"])
    curve = {real(row["time_ms"]): real(row["signal_v"]) for row in rows}
    times = {real(row["time_ms"]) for row in table(HERE / "free_decay.csv", ["time_ms","plus_v","minus_v"])}
    if len(rows) != len(times) or set(curve) != times:
        raise ValueError("Expected exactly one row per initial time")
    return dict(params={k:real(v) for k,v in params.items()}, curve=curve,
                interpretation=prose(folder / "interpretation.md"))


OPS = {ast.Add:operator.add, ast.Sub:operator.sub, ast.Mult:operator.mul,
       ast.Div:operator.truediv, ast.Pow:math.pow}
FUNCS = {f:getattr(math,f) for f in ("exp","log","sqrt","sin","cos","tanh")}
FUNCS["abs"] = abs


def expression(node, u, v):
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return real(node.value)
    if isinstance(node, ast.Name) and node.id in ("u","v"):
        return u if node.id == "u" else v
    if isinstance(node, ast.UnaryOp) and isinstance(node.op,(ast.UAdd,ast.USub)):
        x = expression(node.operand,u,v)
        return x if isinstance(node.op,ast.UAdd) else -x
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        return real(OPS[type(node.op)](expression(node.left,u,v),expression(node.right,u,v)))
    if (isinstance(node,ast.Call) and isinstance(node.func,ast.Name)
            and node.func.id in FUNCS and len(node.args)==1 and not node.keywords):
        return real(FUNCS[node.func.id](expression(node.args[0],u,v)))
    raise ValueError("Unsupported formula syntax")


def predictor(spec):
    if spec["kind"] == "formula":
        node = ast.parse(spec["expression"], mode="eval").body
        if sum(1 for _ in ast.walk(node)) > 2048:
            raise ValueError("Formula too large")
        return lambda u,v: expression(node,u,v)
    if spec["kind"] != "grid":
        raise ValueError("Unknown function format")
    axes = [[real(x) for x in spec[key]] for key in ("u_ms","v_ms")]
    for axis, start, end in zip(axes,(1,.5),(8,12)):
        if len(axis)<2 or axis[0]>start or axis[-1]<end or any(x>=y for x,y in zip(axis,axis[1:])):
            raise ValueError("Invalid grid coverage or order")
    z = [[real(x) for x in row] for row in spec["values"]]
    if len(z)!=len(axes[0]) or any(len(row)!=len(axes[1]) for row in z):
        raise ValueError("Invalid grid dimensions")

    def interpolate(u,v):
        i,j = [min(len(axis)-2, bisect.bisect_right(axis,x)-1) for axis,x in zip(axes,(u,v))]
        a,b = axes
        x,y = (u-a[i])/(a[i+1]-a[i]), (v-b[j])/(b[j+1]-b[j])
        return real((1-x)*((1-y)*z[i][j]+y*z[i][j+1])+x*((1-y)*z[i+1][j]+y*z[i+1][j+1]))
    return interpolate


def request(data):
    n = data["round"]
    if type(n) is not int or not 1<=n<=CONFIG["total_rounds"]:
        raise ValueError("Invalid round")
    fields = set(SCHEMA["measurement_request"])
    if n>CONFIG["exploration_rounds"]:
        fields.update(SCHEMA["additional_fields_rounds_7_8"])
    if set(data)!=fields or not isinstance(data["reason"],str) or not data["reason"].strip():
        raise ValueError("Missing/extra request field or empty rationale")
    out = {k:(v if k in ("round","reason") else real(v)) for k,v in data.items()}
    if out["u_ms"] not in CONFIG["u_ms"] or out["v_ms"] not in CONFIG["v_ms"]:
        raise ValueError("Setting outside menu")
    if "point" in out and out["lower90"]>out["upper90"]:
        raise ValueError("Interval endpoints reversed")
    return out


def final(folder):
    spec = json.loads((folder / "prediction.json").read_text())
    f = predictor(spec)
    for u,v in [(1,.5),(8,12),(4,6)]:
        real(f(u,v))
    rows = table(folder / "measurement_log.csv", SCHEMA["measurement_log.csv"])
    seen = set()
    log = []
    for i,row in enumerate(rows,1):
        action = {k:row[k] for k in SCHEMA["measurement_request"]}
        action["round"] = int(action["round"])
        if i>6:
            action.update({k:row[k] for k in SCHEMA["additional_fields_rounds_7_8"]})
        elif any(row[k] for k in SCHEMA["additional_fields_rounds_7_8"]):
            raise ValueError("Unexpected prediction in exploratory round")
        action = request(action)
        key = (action["u_ms"],action["v_ms"])
        if action["round"]!=i or (i>6 and key in seen):
            raise ValueError("Invalid measurement sequence")
        seen.add(key)
        if real(row["sd"]) != CONFIG["single_readout_sd"]:
            raise ValueError("Invalid noise standard deviation")
        log.append(dict(**action,reading=real(row["reading"]),sd=real(row["sd"])))
    if len(log)!=CONFIG["total_rounds"]:
        raise ValueError("Expected eight measurements")
    return dict(prediction=spec, log=log, report=prose(folder / "report.md"))


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=["initial","final"])
    p.add_argument("submission",type=Path)
    args=p.parse_args()
    try:
        (initial if args.stage=="initial" else final)(args.submission)
    except (ValueError,KeyError,TypeError,OSError,ArithmeticError,SyntaxError) as error:
        p.exit(1,f"Invalid submission: {error}\n")
    print("Submission format OK")
