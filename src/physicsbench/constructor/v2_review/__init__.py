"""Optional V2 review decisions. The original grade remains the IRT input."""

from math import isfinite


def screen(score, flags):
    """Route one anonymous review without turning a risk flag into a zero."""
    if type(score) not in (int, float) or not isfinite(score) or not 0 <= score <= 100:
        raise ValueError("Expected a finite score from 0 to 100")
    keys = ("fatal", "unsupported", "incomplete")
    if not isinstance(flags, dict) or any(type(flags.get(k)) is not bool for k in keys):
        return "unverified"
    if flags["fatal"] or flags["unsupported"]:
        return "review"
    return "below" if score < 80 else "eligible"
