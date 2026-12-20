"""Prepare paper datasets independently or retry a previous acquisition."""
from dataclasses import replace
import json
from pathlib import Path

from ..constructor.sources import prepare_datasets
from ._jsonl import open_input, read_articles


def register(commands):
    parser = commands.add_parser("datasets", help=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("-i", "--input", type=Path, help="One ResearchMetadata JSON file or -")
    group.add_argument("--retry", action="store_true", help="Retry failures and verify existing files")
    parser.add_argument("-o", "--output", type=Path, required=True, help="Acquisition directory")


def run(input, retry, output):
    record = None
    if not retry:
        with open_input(input) as stream:
            record, = read_articles(stream)
        if input != Path("-"):
            record = replace(record, **{
                name: input.resolve().parent / path for name in ("source_path", "pdf_path")
                if (path := getattr(record, name))})
    report = prepare_datasets(output, record)
    print(json.dumps(report), flush=True)
    if report["discovery_error"] or any(s != "included" for s in report["datasets"].values()):
        raise RuntimeError("Dataset acquisition incomplete. See the manifest for details")
