"""Recompute Table 4 from the two mean profiles with plain Python."""
import csv
import json
from math import exp, pi
from pathlib import Path


def predict(profile, wavelength):
    weights = [exp(-2 * pi * y / wavelength) for y, u in profile]
    numerator = denominator = 0.0
    for (a, ua), (b, ub), wa, wb in zip(profile, profile[1:], weights, weights[1:]):
        numerator += (b - a) * (max(ua, 10) * wa + max(ub, 10) * wb)
        denominator += (b - a) * (wa + wb)
    speed = numerator / denominator
    for (a, ua), (b, ub) in zip(profile, profile[1:]):
        if ua <= speed <= ub:
            return speed, a + (speed - ua) * (b - a) / (ub - ua)
    raise ValueError("No equivalent height")


def main():
    profiles = {"1000": [], "5200": []}
    with (Path(__file__).resolve().parents[1] / "problem/profiles.csv").open() as f:
        for r in csv.DictReader(f):
            profiles[r["channel"]].append((float(r["y_plus"]), float(r["u_plus"])))
    result = {"counts": []}
    for (label, data), center, name, n in zip(profiles.items(), (1000.512, 5185.897), ("low", "high"), (6, 8)):
        data.append((center, data[-1][1]))
        predictions = [predict(data, 59 * 2**i) for i in range(n)]
        result[name] = [v for v, h in predictions]
        result["counts"].append(sum(30 <= h <= 0.15 * center for v, h in predictions))
    result["max_difference_pct"] = max(100 * abs(b / a - 1) for a, b in zip(result["low"], result["high"]))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
