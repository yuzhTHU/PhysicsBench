"""Classify article metadata read from JSON Lines."""
import argparse
import sys
from collections.abc import Sequence
from contextlib import nullcontext
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from physicsbench.api import DeepseekAPI, OpenRouterAPI
from physicsbench.cli._jsonl import read_articles, write_jsonl
from physicsbench.screening import screen_articles

PROVIDERS = {"openrouter": OpenRouterAPI, "deepseek": DeepseekAPI}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-i", "--input", type=Path, metavar="FILE", required=True,
                        help="Read article metadata from FILE (use - for stdin)")
    parser.add_argument("-o", "--output", type=Path, metavar="FILE", help="Write decisions to FILE (default: stdout)")
    parser.add_argument("--provider", choices=PROVIDERS, default="openrouter")
    parser.add_argument("--model", metavar="MODEL", required=True, help="Exact model ID at the selected provider")
    args = parser.parse_args(argv)
    try:
        source = nullcontext(sys.stdin) if args.input == Path("-") else args.input.open(encoding="utf-8")
        with source as stream:
            api = PROVIDERS[args.provider](args.model)
            decisions = screen_articles(read_articles(stream), api)
            rows = ({
                "id": decision.article.id,
                "title": decision.article.title,
                "url": decision.article.url,
                "decision": "保存" if decision.keep else "不保存",
                "reason": decision.reason,
            } for decision in decisions)
            write_jsonl(rows, args.output)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
