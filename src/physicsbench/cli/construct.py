"""Construct one physics task per incoming research metadata record."""
from dataclasses import replace
import json
import sys
from pathlib import Path

from ..constructor import CONSTRUCTORS, UnsuitableResearch
from ._jsonl import open_input, read_articles


def register(commands):
    parser = commands.add_parser("construct", help=__doc__)
    kinds = parser.add_subparsers(dest="kind", required=True)
    for name, cls in CONSTRUCTORS.items():
        kinds.add_parser(name, parents=[cls.get_parser()])


def run(kind: str, input: Path | None, no_print_path: bool, **options) -> None:
    constructor = CONSTRUCTORS[kind](**options)
    count = 0
    with open_input(input) as stream:
        for record in read_articles(stream):
            if input and input != Path("-"):
                relative = {name: input.resolve().parent / p for name in ("pdf_path", "source_path")
                            if (p := getattr(record, name)) and not p.is_absolute()}
                record = replace(record, **relative)
            try:
                result = constructor.construct(record)
            except UnsuitableResearch as exc:
                result = exc.to_dict()
            count += 1
            if isinstance(result, dict):
                print(json.dumps(result, ensure_ascii=False), file=sys.stderr, flush=True)
            elif not no_print_path:
                print(result.resolve(), flush=True)
    if not count:
        raise ValueError("Expected research metadata on the input stream")
