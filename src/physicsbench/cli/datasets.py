"""Prepare paper datasets independently or retry a previous acquisition."""
from dataclasses import replace
import json
from pathlib import Path

from ..api.gateways import GatewayAPI
from ..collector.utils import positive_int
from ..constructor.sources import prepare_datasets
from ._jsonl import open_input, read_articles


def register(commands):
    parser = commands.add_parser("datasets", help=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("-i", "--input", type=Path, help="One ResearchMetadata JSON file or -")
    group.add_argument("--separate-from", type=Path, help="Audit private tables in an existing acquisition")
    group.add_argument("--retry", action="store_true", help="Retry failures and verify existing files")
    parser.add_argument("--dataset-discovery", choices=("rules", "model"), default="rules")
    parser.add_argument("--recovery-skills", action="append", type=Path,
                        help="Enable model discovery and recovery with */SKILL.md under DIR (repeatable)")
    parser.add_argument("--private-data-mb", type=positive_int, help="Private acquisition limit in decimal MB")
    parser.add_argument("-o", "--output", type=Path, required=True, help="Acquisition directory")


def run(input, retry, output, dataset_discovery, private_data_mb, recovery_skills, separate_from=None):
    if separate_from:
        from ..constructor.datasets.columns import separate
        if recovery_skills or private_data_mb or dataset_discovery != "rules":
            raise ValueError("Acquisition options do not apply to saved tables")
        if output.exists() and any(output.iterdir()):
            raise ValueError("Select an empty output directory for column review")
        report = separate(separate_from, GatewayAPI(), output=output)
        print(json.dumps(report), flush=True)
        return
    record = None
    if not retry:
        with open_input(input) as stream:
            record, = read_articles(stream)
        if input != Path("-"):
            record = replace(record, **{
                name: input.resolve().parent / path for name in ("source_path", "pdf_path")
                if (path := getattr(record, name))})
    if retry and dataset_discovery == "model":
        raise ValueError("Retry reuses the saved classification. Use a new directory to reclassify")
    report = prepare_datasets(output, record,
                              data_api=GatewayAPI() if dataset_discovery == "model" or recovery_skills else None,
                              recovery_skills=recovery_skills,
                              private_limit=private_data_mb * 1_000_000 if private_data_mb else None)
    print(json.dumps(report), flush=True)
    if report["discovery_error"] or any(s != "included" for s in report["datasets"].values()):
        raise RuntimeError("Dataset acquisition incomplete. See the manifest for details")
