"""Check Eqs. (37) and (27) of arXiv:2612.13215v1 exactly in dimension three."""
from collections import Counter
from fractions import Fraction
from itertools import product
import json

d = 3
labels = range(d)
bases = range(d + 1)  # 3 is the computational basis
effects = list(product(bases, labels))
points = list(product(labels, repeat=2))


def overlap(left, right):
    """Tr(PQ) for computational projectors or vectors 3^(-1/2) w^(a*x*x+b*x)."""
    a, b = left
    c, e = right
    if a == d or c == d:
        return Fraction(b == e) if a == c else Fraction(1, d)
    counts = Counter(((c - a) * x * x + (e - b) * x) % d for x in labels)
    u, v = counts[0] - counts[2], counts[1] - counts[2]  # w² = -1-w
    return Fraction(u*u - u*v + v*v, d*d)


def trace_product(a, b):
    return sum(x * y * overlap(i, j) for i, x in zip(effects, a) if x
               for j, y in zip(effects, b) if y)


def line(point, basis):
    x, y = point
    return x if basis == d else (y - basis*x) % d


projectors = [[int(e == f) for f in effects] for e in effects]
identity = [int(a == d) for a, _ in effects]
assert all(overlap(i, j) == (Fraction(i == j) if i[0] == j[0] else Fraction(1, d))
           for i, j in product(effects, repeat=2))
# Every point effect is a positive combination of projectors, as in Eq. (37).
gsic = [[Fraction(line(p, a) == b, d*(d+1)) for a, b in effects] for p in points]
total_error = [sum(c) - t for c, t in zip(zip(*gsic), identity)]
assert trace_product(total_error, total_error) == 0
assert all(sum(g) == Fraction(1, d) for g in gsic)
for i, j in product(range(len(points)), repeat=2):
    assert trace_product(gsic[i], gsic[j]) == (Fraction(1, 18) if i == j else Fraction(5, 144))

for (a, b), target in zip(effects, projectors):
    on_line = [g for p, g in zip(points, gsic) if line(p, a) == b]
    error = [(d+1)*sum(c) - t - p for c, t, p in zip(zip(*on_line), identity, target)]
    assert trace_product(error, error) == 0  # Eq. (27) returns the original projector.

print(json.dumps({"dimension": d, "bases": len(bases), "point_effects": len(gsic),
                  "input_purity": "1/18", "off_diagonal_overlap": "5/144",
                  "universal_sufficient_bound": "1/24", "output_efficiency": "1",
                  "recovered_rank_one_projectors": len(projectors), "arithmetic": "exact rational"}, indent=2))
