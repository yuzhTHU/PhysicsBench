"""Read token counts reported by a Codex exec event stream."""

import json
from pathlib import Path

_COUNTERS = ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens", "total_tokens")


def read_codex_usage(path: Path) -> dict[str, int] | None:
    """Return the last completed turn's reported usage, if available."""
    if not path.is_file():
        return None
    usage = None
    with path.open(encoding="utf-8", errors="replace") as stream:
        for line in stream:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if not isinstance(event, dict) or event.get("type") != "turn.completed":
                continue
            reported = event.get("usage")
            if isinstance(reported, dict):
                counts = {key: reported[key] for key in _COUNTERS
                          if type(reported.get(key)) is int and reported[key] >= 0}
                if counts:
                    usage = counts
    if usage is not None and "input_tokens" in usage and "output_tokens" in usage:
        usage.setdefault("total_tokens", usage["input_tokens"] + usage["output_tokens"])
    return usage
