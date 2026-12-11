"""Direct trajectory check of the finite-time effective-clock transform."""
import argparse
import csv
from bisect import bisect_right
from math import exp, sqrt
from pathlib import Path
from random import Random
from statistics import mean, stdev
from scipy.special import hyp1f1

def one_history(rng, t, rate):
    times, ages = [0.0], [0.0]
    event = rng.expovariate(rate)
    while event < t:
        past = rng.random() * event
        j = bisect_right(times, past) - 1
        ages.append(ages[j] + past - times[j])
        times.append(event)
        event += rng.expovariate(rate)
    return ages[-1] + t - times[-1]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('input_dir', type=Path)
    parser.add_argument('output_dir', type=Path)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    rng = Random(672)
    with (args.output_dir / 'evidence.csv').open('w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['t', 'r', 's', 'histories', 'simulation', 'standard_error', 'exact'])
        for t in [2, 20, 100]:
            r, s = 1, 0.5
            values = [exp(-s * one_history(rng, t, r)) for _ in range(12000)]
            estimate, se = mean(values), stdev(values) / sqrt(len(values))
            exact = hyp1f1(s / (r + s), 1, -(r + s) * t)
            assert abs(estimate - exact) < 4 * se
            w.writerow([t, r, s, len(values), estimate, se, exact])
if __name__ == '__main__':
    main()
