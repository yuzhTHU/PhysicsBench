"""Operator-side session recorder for the eight-shot echo experiment."""
import argparse
import csv
import json
import math
import random
import secrets
import sqlite3
import sys
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"problem"))
import check_submission as public


def pack(obj):
    return json.dumps(obj,allow_nan=False,sort_keys=True,ensure_ascii=False)


@contextmanager
def session(path, create=False):
    db=sqlite3.connect(Path(path).resolve().as_uri()+("?mode=rwc" if create else "?mode=rw"),uri=True)
    try:
        db.execute("BEGIN IMMEDIATE")
        yield db
        db.commit()
    finally:
        db.close()


def signal(u,v,g,b):
    return math.exp(-.7*(b*(u+v)+(1-b)*abs(u-g*v)))


def initialize(path, seed=None):
    rng=random.Random(seed if seed is not None else secrets.randbits(128))
    with session(path,True) as db:
        db.execute("CREATE TABLE sample (g REAL,b REAL,noise_key TEXT)")
        db.execute("CREATE TABLE frozen (stage TEXT PRIMARY KEY, payload TEXT)")
        db.execute("CREATE TABLE measurements (n INTEGER PRIMARY KEY, action TEXT, reading REAL)")
        db.execute("INSERT INTO sample VALUES (?,?,?)",(rng.uniform(.5,2.5),rng.uniform(.025,.28),str(rng.getrandbits(128))))


def freeze(db,stage,payload):
    old=db.execute("SELECT payload FROM frozen WHERE stage=?",(stage,)).fetchone()
    text=pack(payload)
    if old is None:
        db.execute("INSERT INTO frozen VALUES (?,?)",(stage,text))
    elif old[0]!=text:
        raise ValueError(f"{stage} has already been frozen")


def freeze_initial(path,folder):
    payload=public.initial(folder)
    with session(path) as db:
        freeze(db,"initial",payload)


def logged(db):
    rows=db.execute("SELECT action,reading FROM measurements ORDER BY n")
    return [dict(**json.loads(action),reading=reading,sd=public.CONFIG["single_readout_sd"]) for action,reading in rows]


def measure(path,data):
    a=public.request(data)
    with session(path) as db:
        if not db.execute("SELECT 1 FROM frozen WHERE stage='initial'").fetchone():
            raise ValueError("Freeze the initial submission first")
        rows=logged(db)
        n=a["round"]
        if n<=len(rows):
            old=rows[n-1]
            if any(old[k]!=v for k,v in a.items()):
                raise ValueError("This measurement is already committed")
            return {k:old[k] for k in ("round","reading","sd")}
        if n!=len(rows)+1:
            raise ValueError("Submit the next round in order")
        if n>6 and any((r["u_ms"],r["v_ms"])==(a["u_ms"],a["v_ms"]) for r in rows):
            raise ValueError("Final two settings must each be new")
        g,b,key=db.execute("SELECT * FROM sample").fetchone()
        sd=public.CONFIG["single_readout_sd"]
        reading=round(signal(a["u_ms"],a["v_ms"],g,b)+random.Random(f"{key}/{n}").gauss(0,sd),10)
        db.execute("INSERT INTO measurements VALUES (?,?,?)",(n,pack(a),reading))
    return dict(round=n,reading=reading,sd=sd)


def export_log(path,output):
    with session(path) as db:
        rows=logged(db)
    with Path(output).open("w",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=public.SCHEMA["measurement_log.csv"])
        writer.writeheader()
        writer.writerows(rows)


def finish(path,folder):
    payload=public.final(folder)
    with session(path) as db:
        if payload.pop("log")!=logged(db):
            raise ValueError("Submitted log differs from operator history")
        freeze(db,"final",payload)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    commands=p.add_subparsers(dest="cmd",required=True)
    for name in ("init","freeze","measure","export","finish"):
        cmd=commands.add_parser(name)
        cmd.add_argument("state",type=Path)
        if name=="init":
            cmd.add_argument("--seed",type=int)
        else:
            cmd.add_argument("input_or_output",type=Path)
    args=p.parse_args()
    try:
        if args.cmd=="init": initialize(args.state,args.seed)
        elif args.cmd=="freeze": freeze_initial(args.state,args.input_or_output)
        elif args.cmd=="export": export_log(args.state,args.input_or_output)
        elif args.cmd=="finish": finish(args.state,args.input_or_output)
        else: print(pack(measure(args.state,json.loads(args.input_or_output.read_text()))))
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error,SyntaxError,ArithmeticError) as error:
        p.exit(1,f"Experiment error: {error}\n")
