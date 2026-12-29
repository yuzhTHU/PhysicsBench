"""Build the prediction component of a modeling task from a supplied archive.

The author locks the split. This class does not assign scientific credit for
a mechanism, and cannot infer whether a split is scientifically appropriate.
"""
from dataclasses import dataclass
import json
from pathlib import Path
from typing import Sequence

from .harbor_native import ResearchEnvironment, ScientificVerifier, construct_native
from .measurement import ArchiveSession, Measurement


@dataclass(frozen=True)
class DataModelingConstructor:
    """Standalone native task constructor. No reference solution or LLM required."""

    instruction: str
    dockerfile: str = "FROM python:3.11-slim\nWORKDIR /work\nCOPY public/ /work/\n"

    def construct(self, destination: Path, rows: Sequence[Measurement], *,
                  train: Sequence[int], test: Sequence[int],
                  groups: Sequence[str] | None = None) -> Path:
        """Withhold unselected data. Require a disjoint, positive prediction task."""
        if not self.instruction.strip() or not train or not test:
            raise ValueError("Provide a research brief, observations and prediction targets")
        records = tuple(rows)
        if len({len(r.coordinate) for r in records}) != 1:
            raise ValueError("Inconsistent coordinates")
        session = ArchiveSession(records, hidden=tuple(test), budget=len(train))
        session.measure(list(train))
        if groups is not None:
            if len(groups) != len(records) or any(not isinstance(g, str) or not g for g in groups):
                raise ValueError("Provide an identifier for every independent group")
            if {groups[i] for i in train} & {groups[i] for i in test}:
                raise ValueError("Groups overlap across the holdout")
        if any(records[i].value <= 0 for i in (*train, *test)):
            raise ValueError("The logarithmic score requires positive observations")
        data = dict(measurements=[vars(records[i]) for i in train],
                    test=[records[i].coordinate for i in test])
        env = ResearchEnvironment(
            self.instruction + '\nUse /work/data.json. Write /logs/artifacts/result.json '
            'as {"prediction":[...]} with one finite positive number in test order. '
            'Reward is exp(-mean absolute log error). This measures prediction only. '
            'Any scientific explanation is reviewed separately. Maximum file size 1 MB.',
            self.dockerfile, {'data.json': json.dumps(data, allow_nan=False)})
        private = {'truth.json': json.dumps([records[i].value for i in test]),
                   'check.py': _CHECK}
        return construct_native(destination, env, ScientificVerifier(
            '#!/bin/sh\nset -eu\nmkdir -p /logs/verifier\npython -I /tests/check.py\n', private))


_CHECK = '''import json, math
from pathlib import Path

def score(artifact, truth):
    if artifact.is_symlink() or not artifact.is_file() or artifact.stat().st_size > 1000000:
        return 0.0
    try:
        values = json.loads(artifact.read_text())["prediction"]
        if not isinstance(values, list) or len(values) != len(truth):
            return 0.0
        if not all(type(v) in (float, int) and math.isfinite(v) and v > 0 for v in values):
            return 0.0
        loss = math.fsum(abs(math.log(v) - math.log(t)) for v, t in zip(values, truth))
        return math.exp(-loss / len(truth))
    except (TypeError, ValueError, KeyError, OverflowError, RecursionError, OSError):
        return 0.0

if __name__ == "__main__":
    truth = json.loads(Path("/tests/truth.json").read_text())
    reward = score(Path("/logs/artifacts/result.json"), truth)
    Path("/logs/verifier/reward.json").write_text(json.dumps({"reward": reward}))
'''
