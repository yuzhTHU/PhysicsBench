"""Fetch article metadata from a selected source and emit JSON Lines."""
import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from xml.etree.ElementTree import ParseError

if not __package__:
    # Direct execution starts with the cli directory on the import path.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from physicsbench.cli._jsonl import write_jsonl
from physicsbench.fetchers import FETCHERS


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    output = argparse.ArgumentParser(add_help=False)
    output.add_argument("-o", "--output", type=Path, metavar="FILE", default=argparse.SUPPRESS,
                        help="Write metadata to FILE (default: stdout)")
    parser.add_argument("-o", "--output", type=Path, metavar="FILE", help="Write metadata to FILE (default: stdout)")
    sources = parser.add_subparsers(dest="source", required=True)
    for name, fetcher in FETCHERS.items():
        sources.add_parser(name, parents=[fetcher.get_parser(), output])
    options = vars(parser.parse_args(argv))
    fetcher = FETCHERS[options.pop("source")]
    destination = options.pop("output", None)
    try:
        articles = fetcher(**options).fetch()
        write_jsonl((article.to_dict() for article in articles), destination)
    except (OSError, ValueError, KeyError, TypeError, ParseError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
