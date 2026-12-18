"""Summarize or fit an IRT model to a batch of grading reports."""

import sys
from collections.abc import Iterator
from pathlib import Path

from ..analysis import irt, irt_4pl, irt_fixed, summarize
from ..analysis.irt import DEFAULT_SCORE_NOISE
from ..analysis.public_eci import EPOCH_ECI_CSV, load_eci_scores
from ..store import read_json, write_json
from ._jsonl import read_objects
from ._streams import write_rows

_METHODS = {"summary": summarize, "irt": irt, "irt-4pl": irt_4pl, "irt-fixed": irt_fixed}


def register(commands):
    parser = commands.add_parser("analysis", help=__doc__)
    methods = parser.add_subparsers(dest="method", required=True)
    for name in _METHODS:
        sub = methods.add_parser(name)
        sub.add_argument("-i", "--input", type=Path, metavar="PATH", help="Report directory or JSON/JSONL file (default: stdin)")
        sub.add_argument("-o", "--output", type=Path, metavar="JSON", help="Write results to a JSON file (default: stdout)")
        if name != "summary":
            sub.add_argument("--score-noise", type=float, default=DEFAULT_SCORE_NOISE,
                             help="Beta likelihood standard deviation at 50%% expected score")
        if name == "irt-fixed":
            sub.add_argument("--eci-file", type=Path, metavar="CSV",
                             help="Local Model/eci CSV (default: download Epoch AI's public scores)")
            sub.add_argument("--model-map", type=Path, metavar="JSON",
                             help="Map solver model IDs to published model names")


def _reports(source: Path | None, output: Path | None) -> Iterator[dict]:
    if source is None or source == Path("-"):
        yield from (report for _, report in read_objects(sys.stdin, description="a grading report"))
        return
    if source.is_dir():
        destination = output.resolve() if output is not None else None
        paths = sorted(path for path in source.iterdir() if path.is_file() and path.suffix in {".json", ".jsonl"}
                       and path.resolve() != destination)
    else:
        paths = [source]
    for path in paths:
        try:
            with path.open(encoding="utf-8") as stream:
                for _, report in read_objects(stream, description="a grading report"):
                    if not report.get("solver") and report.get("run_metadata_path"):
                        report["run_metadata_path"] = str(path.parent / report["run_metadata_path"])
                    yield report
        except (OSError, ValueError) as error:
            raise ValueError(f"{path}: {error}") from error


def run(method: str, input: Path | None, output: Path | None, *,
        score_noise: float = DEFAULT_SCORE_NOISE, eci_file: Path | None = None, model_map: Path | None = None) -> None:
    reports = _reports(input, output)
    if method == "summary":
        result = summarize(reports)
    elif method == "irt-fixed":
        scores = load_eci_scores(eci_file)
        aliases = read_json(model_map) if model_map is not None else None
        source = str(eci_file.resolve()) if eci_file is not None else EPOCH_ECI_CSV
        result = irt_fixed(reports, scores, model_map=aliases, eci_source=source, score_noise=score_noise)
    else:
        result = _METHODS[method](reports, score_noise=score_noise)
    if output is None or output == Path("-"):
        write_rows([result])
    else:
        write_json(output, result)
