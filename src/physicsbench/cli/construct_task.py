"""Ask Codex to construct and verify a benchmark task from article metadata."""
import argparse
import re
import sys
from collections.abc import Sequence
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from physicsbench.cli._jsonl import open_input, read_articles
from physicsbench.constructors import ExperimentalPhysicsConstructor
from physicsbench.task_creation import create_task

CONSTRUCTORS = {"experimental": ExperimentalPhysicsConstructor}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-i", "--input", type=Path, metavar="FILE", help="Article metadata JSONL (default: stdin)")
    parser.add_argument("--article-id", help="Select an article from a JSONL file with multiple entries")
    parser.add_argument("--constructor", choices=("general", *CONSTRUCTORS), default="general",
                        help="Select authoring instructions and demo (default: general)")
    parser.add_argument("--prompt", default="", help="Additional authoring instructions (required with general)")
    parser.add_argument("-C", "--workdir", required=True, type=Path, metavar="DIR", help="Existing working directory for Codex")
    parser.add_argument("-o", "--task-dir", metavar="NAME", help="Name inside --workdir (default: derived from article ID)")
    parser.add_argument("--model", help="Codex model override")
    parser.add_argument("--timeout", type=int, default=900, help="Codex authoring time in seconds")
    parser.add_argument("--check-timeout", type=int, default=120, help="Time per offline verification command in seconds")
    args = parser.parse_args(argv)
    if args.constructor == "general" and not args.prompt.strip():
        parser.error("--prompt is required with the general constructor")
    try:
        with open_input(args.input) as stream:
            articles = [article for article in read_articles(stream, skip_rejected=True)
                        if not args.article_id or article.id == args.article_id]
        if not articles:
            raise ValueError("Input has no eligible article matching the selection")
        if len(articles) != 1:
            raise ValueError("Input must select exactly one article; use --article-id to select one")
        article = articles[0]
        name = args.task_dir
        if name is None:
            name = re.sub(r"[^a-z0-9]+", "-", article.id.lower()).strip("-")[:81] or "task"
        constructor = CONSTRUCTORS.get(args.constructor)
        construct = constructor().construct if constructor else create_task
        task = construct(article, args.prompt, args.workdir, name,
                         model=args.model, timeout=args.timeout, check_timeout=args.check_timeout)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    print(task)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
