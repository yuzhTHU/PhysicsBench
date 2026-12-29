"""Finite archives for interactive experiments.

Only the orchestrator imports this module. Send a serialized view and replies
to the agent, never the archive, the session itself or the hidden split.
"""
from copy import deepcopy
from dataclasses import dataclass
import json
from threading import Lock


@dataclass(frozen=True)
class Measurement:
    coordinate: tuple[float, ...]
    value: float
    uncertainty: float | None = None

    def __post_init__(self):
        if not isinstance(self.coordinate, tuple) or not self.coordinate:
            raise ValueError('Missing coordinate')
        for n in (*self.coordinate, self.value):
            if type(n) not in (int, float):
                raise ValueError('Numeric coordinates and values required')
        u = self.uncertainty
        if u is not None and (type(u) not in (int, float) or u < 0):
            raise ValueError('Invalid uncertainty')
        json.dumps(vars(self), allow_nan=False)


class ArchiveSession:
    """One budget per instance. Concurrent requests commit atomically."""

    def __init__(self, rows: tuple[Measurement, ...], *, hidden: tuple[int, ...],
                 budget: int):
        self._rows = tuple(rows)
        if len(set(r.coordinate for r in rows)) != len(rows):
            raise ValueError('Aggregate replicates or add a replicate coordinate')
        if (len(set(hidden)) != len(hidden) or
                any(type(i) is not int or not 0 <= i < len(rows) for i in hidden)):
            raise ValueError('Invalid holdout')
        if type(budget) is not int or not 0 < budget <= len(rows) - len(hidden):
            raise ValueError('Invalid measurement budget')
        self._hidden = tuple(hidden)
        self._budget = budget
        self._lock = Lock()
        self._taken = set()
        self._history = []

    def view(self):
        with self._lock:
            return dict(coordinates=[list(r.coordinate) for r in self._rows],
                        holdout=list(self._hidden), remaining=self._budget - len(self._taken),
                        measurements=deepcopy(self._history))

    def measure(self, indices: list[int]):
        if not isinstance(indices, list) or not indices or any(type(i) is not int for i in indices):
            raise ValueError('Expected a nonempty array of integer indices')
        ids = tuple(indices)
        with self._lock:
            if len(ids) + len(self._taken) > self._budget:
                raise ValueError('Insufficient budget')
            if len(set(ids)) != len(ids) or any(
                i < 0 or i >= len(self._rows) or i in self._hidden or i in self._taken
                for i in ids
            ):
                raise ValueError('Unavailable measurement')
            reply = [dict(index=i, value=self._rows[i].value,
                          uncertainty=self._rows[i].uncertainty) for i in ids]
            self._taken.update(ids)
            self._history.append(reply)
            return deepcopy(reply)
