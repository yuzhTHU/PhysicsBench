"""Replay Step 1 arXiv intake. Offline scoring uses the saved metadata and decisions."""
import argparse
import csv
import gzip
import hashlib
import json
import random
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from physicsbench.collector.arxiv_collector import ArxivCollector, SCREEN_BATCH_SIZE, SCREEN_MODEL, SCREEN_PROMPT
from physicsbench.core import ResearchMetadata

HERE = Path(__file__).resolve().parent
TITLE = re.compile(
    r"\b(review|tutorial|overview|perspective|lectures?|roadmap|guide|primer|introduction|handbook|"
    r"software|toolkit|pipeline|benchmark\w*|forecast\w*|prospects?|outlook|challenges?|proposal|"
    r"white paper|design)\b", re.I,
)
ABSTRACT = re.compile(
    r"\b(this (?:review|tutorial|perspective|roadmap)|we (?:briefly )?(?:review|summari[sz]e|survey)|"
    r"pedagogical|educational|an overview|proof.of.concept|community.white.paper)\b", re.I,
)


def read_jsonl(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


def corpus(name="candidates.jsonl.gz"):
    return [ResearchMetadata.from_dict(row) for row in read_jsonl(HERE / name)]


def cohorts(records):
    ordered = sorted(records, key=lambda r: r.id)
    random_ids = {r.id for r in random.Random(20261210).sample(ordered, 100)}
    return {
        r.id: "random" if r.id in random_ids else "enriched"
        for r in ordered if r.id in random_ids or TITLE.search(r.title) or ABSTRACT.search(r.summary)
    }


def holdout_ids():
    pool = (HERE / "holdout-pool.txt").read_text(encoding="utf-8").splitlines()
    return random.Random(20261207).sample(pool, 100)


def reference(name, groups):
    with (HERE / name).open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    labels = {r["id"]: r["reference"] for r in rows}
    if len(rows) != len(groups) or labels.keys() != groups.keys():
        raise ValueError(f"Reference IDs do not match the sample in {name}")
    for row in rows:
        if row["cohort"] != groups[row["id"]] or row["reference"] not in {"keep", "exclude", "unclear"}:
            raise ValueError(f"Invalid reference row for {row['id']}")
    return labels


def infer(batch):
    decisions = ArxivCollector(screen_model=SCREEN_MODEL).screen_batch(batch)
    return [{"id": r.id, "version": r.version, "keep": d.keep, "origin": d.origin,
             "result_type": d.result_type, "reason": d.reason} for r, d in zip(batch, decisions, strict=True)]


def rescreen(records, output):
    batches = [records[i:i + SCREEN_BATCH_SIZE] for i in range(0, len(records), SCREEN_BATCH_SIZE)]
    temporary = output.with_suffix(".tmp")
    with ThreadPoolExecutor(max_workers=4) as pool, temporary.open("w", encoding="utf-8") as stream:
        for rows in pool.map(infer, batches):
            for row in rows:
                print(json.dumps(row, ensure_ascii=False), file=stream)
            stream.flush()
    temporary.replace(output)


def predictions(records, name):
    rows = read_jsonl(HERE / name)
    expected = {(r.id, r.version) for r in records}
    if (len(rows) != len(records) or {(r["id"], r["version"]) for r in rows} != expected
            or any(type(r["keep"]) is not bool for r in rows)):
        raise ValueError(f"Incomplete predictions in {name}")
    return {r["id"]: r["keep"] for r in rows}


def score(ids, labels, decisions):
    counts = dict(tp=0, fp=0, tn=0, fn=0, unclear=0)
    for key in ids:
        if labels[key] == "unclear":
            counts["unclear"] += 1
        elif labels[key] == "keep":
            counts["tp" if decisions[key] else "fn"] += 1
        else:
            counts["fp" if decisions[key] else "tn"] += 1

    def ratio(n, d):
        return round(n / d, 5) if d else None

    tp, fp, tn, fn = (counts[k] for k in ("tp", "fp", "tn", "fn"))
    return {**counts, "false_fraction_of_kept": ratio(fp, tp + fp),
            "false_positive_rate": ratio(fp, fp + tn), "recall": ratio(tp, tp + fn)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rescreen", action="store_true", help="Call OpenRouter and replace the saved predictions")
    args = parser.parse_args()
    records, holdout = corpus(), corpus("holdout.jsonl.gz")
    groups = cohorts(records)
    independent = holdout_ids()
    if [r.id for r in holdout] != independent or {r.id for r in records}.intersection(independent):
        raise ValueError("Holdout must match the independent December 7 sample")
    labels = reference("reference.csv", groups)
    other_labels = reference("holdout-reference.csv", dict.fromkeys(independent, "holdout"))
    result_path = HERE / "metrics.json"
    if args.rescreen:
        run = {"model": SCREEN_MODEL, "batch_size": SCREEN_BATCH_SIZE,
               "prompt_sha256": hashlib.sha256(SCREEN_PROMPT.encode()).hexdigest()}
        rescreen(records, HERE / "decisions.jsonl")
        rescreen(holdout, HERE / "holdout-decisions.jsonl")
    else:
        run = json.loads(result_path.read_text(encoding="utf-8"))["run"]

    old_log = json.loads((HERE.parent / "261209构造审计/intake-replay.json").read_text(encoding="utf-8"))
    excluded = {r["id"] for r in old_log["excluded"]}
    if old_log["cached_inputs"] != len(records) or not excluded.issubset({r.id for r in records}):
        raise ValueError("Historical baseline does not match the corpus")
    old = {r.id: r.id not in excluded for r in records}
    pilot = predictions(records, "pilot-decisions.jsonl.gz")
    new = predictions(records, "decisions.jsonl")
    result = {"run": run, "corpus_size": len(records), "regex_kept": sum(old.values()),
              "pilot_kept": sum(pilot.values()), "model_kept": sum(new.values())}
    for group in ("random", "enriched"):
        ids = [k for k, value in groups.items() if value == group]
        result[group] = {"size": len(ids), "regex": score(ids, labels, old),
                         "pilot": score(ids, labels, pilot), "model": score(ids, labels, new)}
    result["holdout"] = {"size": len(independent), "regex": score(independent, other_labels, dict.fromkeys(independent, True)),
                         "model": score(independent, other_labels, predictions(holdout, "holdout-decisions.jsonl"))}
    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    if args.rescreen:
        result_path.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
