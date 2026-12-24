"""Construct one physics task per incoming research metadata record."""
from dataclasses import replace
import json
import sys
from pathlib import Path

from ..constructor import CONSTRUCTORS
from ..constructor.constructor_261224 import Constructor, WORKFLOW
from ._jsonl import open_input, read_articles


def register(commands):
    parser = commands.add_parser("construct", help=__doc__)
    kinds = parser.add_subparsers(dest="kind", required=True)
    for name, cls in CONSTRUCTORS.items():
        kind = kinds.add_parser(name, parents=[cls.get_parser()])
        kind.set_defaults(output=None, model=None, reasoning_effort=None, include_data=None,
                          supplements=None)
        kind.add_argument("--no-supplements", dest="supplements", action="store_false", default=None)
        kind.add_argument("--workflow", choices=("default", WORKFLOW), default="default")
        kind.add_argument("--max-revisions", type=int, help=f"Total feedback returns for {WORKFLOW} (default 3)")


def run(kind: str, input: Path | None, no_print_path: bool, workflow="default",
        max_revisions=None, **options) -> None:
    options = {k: v for k, v in options.items() if v is not None}
    if workflow == WORKFLOW:
        constructor = Constructor(kind, max_revisions=3 if max_revisions is None else max_revisions, **options)
    else:
        if max_revisions is not None:
            raise ValueError(f"--max-revisions requires --workflow {WORKFLOW}")
        constructor = CONSTRUCTORS[kind](**options)
    count = 0
    with open_input(input) as stream:
        for record in read_articles(stream):
            if input and input != Path("-"):
                relative = {name: input.resolve().parent / p for name in ("pdf_path", "source_path")
                            if (p := getattr(record, name)) and not p.is_absolute()}
                record = replace(record, **relative)
            result = constructor.construct(record)
            count += 1
            if isinstance(result, dict):
                if workflow == WORKFLOW:
                    result = {"id": record.id, **result}
                print(json.dumps(result, ensure_ascii=False), flush=True,
                      file=sys.stderr if workflow == WORKFLOW else sys.stdout)
            elif not no_print_path:
                print(result.resolve(), flush=True)
    if not count:
        raise ValueError("Expected research metadata on the input stream")
