"""Ask Codex to create and verify a benchmark task from article metadata."""
import argparse
import sys
from collections.abc import Sequence
from contextlib import nullcontext
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from physicsbench.cli._jsonl import read_articles
from physicsbench.task_creation import create_task


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-i", "--input", required=True, type=Path, metavar="FILE", help="Article metadata JSONL (- for stdin)")
    parser.add_argument("--article-id", help="Select an article from a JSONL file with multiple entries")
    parser.add_argument("--prompt", required=True, help="Task-authoring instructions")
    parser.add_argument("-C", "--workdir", required=True, type=Path, metavar="DIR", help="Existing working directory for Codex")
    parser.add_argument("-o", "--task-dir", required=True, metavar="NAME", help="Name of the new task directory inside --workdir")
    parser.add_argument("--model", help="Codex model override")
    parser.add_argument("--timeout", type=int, default=900, help="Codex authoring time in seconds")
    parser.add_argument("--check-timeout", type=int, default=120, help="Time per offline verification command in seconds")
    args = parser.parse_args(argv)
    try:
        source = nullcontext(sys.stdin) if args.input == Path("-") else args.input.open(encoding="utf-8")
        with source as stream:
            articles = [article for article in read_articles(stream) if not args.article_id or article.id == args.article_id]
        if len(articles) != 1:
            raise ValueError("Input must select exactly one article; use --article-id for a multi-article input")
        task = create_task(articles[0], args.prompt, args.workdir, args.task_dir,
                           model=args.model, timeout=args.timeout, check_timeout=args.check_timeout)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    print(task)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
