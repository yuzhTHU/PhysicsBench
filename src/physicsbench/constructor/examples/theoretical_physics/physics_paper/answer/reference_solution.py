"""Rebuild the model submission and independent grading probes offline."""
import argparse
import csv
import json
import shutil
from fractions import Fraction
from itertools import chain
from pathlib import Path

HERE = Path(__file__).resolve().parent


def determinant(diagonal, bonds):
    previous, current = 1, diagonal[0] if diagonal else 1
    for index, bond in enumerate(bonds, start=1):
        previous, current = current, diagonal[index] * current - bond**2 * previous
    return current


def probabilities(v, w):
    bonds = list(chain.from_iterable(zip(v, w, strict=True)))
    count = len(bonds) + 1
    diagonal = [0] * count
    weights = []
    for site in range(count):
        left = determinant(diagonal[:site], bonds[:max(0, site - 1)])
        right = determinant(diagonal[site + 1:], bonds[site + 1:])
        cofactor = left * right
        for shift in (2, Fraction(-1, 3)):
            diagonal[site] = shift
            actual = determinant(diagonal, bonds)
            assert actual == shift * cofactor
            assert (actual == 0) == (site % 2 == 1)
        diagonal[site] = 0
        weights.append(abs(cofactor))
    amplitudes = [Fraction(1)]
    for left_hopping, right_hopping in zip(v, w, strict=True):
        amplitudes.extend([0, -amplitudes[-1] * Fraction(left_hopping, right_hopping)])
    norm = sum(value**2 for value in amplitudes)
    result = [value**2 / norm for value in amplitudes]
    assert result == [Fraction(value, sum(weights)) for value in weights]
    return result


def check_tuned_pairs(v, w, values):
    bonds = list(chain.from_iterable(zip(v, w, strict=True)))
    count = len(bonds) + 1
    a = [Fraction(1)]
    for left, right in zip(v, w, strict=True):
        a.append(-a[-1] * Fraction(left, right))
    for p in range(len(a)):
        for q in range(p + 1, len(a)):
            for delta in (Fraction(2), Fraction(-7, 3)):
                u = -delta * values[2*p] / values[2*q]
                diagonal = [0] * count
                diagonal[2*p], diagonal[2*q] = delta, u
                assert determinant(diagonal, bonds) == 0
                # Solve the A-site rows in order, then check the far boundary.
                previous = 0
                b = []
                for j, left in enumerate(v):
                    new = (-diagonal[2*j] * a[j] - previous) / left
                    b.append(new)
                    previous = w[j] * new
                assert previous + diagonal[-1] * a[-1] == 0 and any(b)
                for m, amplitude in enumerate(b, start=1):
                    inside = p < m <= q
                    assert bool(amplitude) == inside
                    for offset in (Fraction(1, 5), Fraction(-3)):
                        diagonal[2*m - 1] = offset
                        assert (determinant(diagonal, bonds) == 0) == (not inside)
                    diagonal[2*m - 1] = 0
                # On the old mode, H'psi/psi differs at the two shifted sites.
                assert delta != u
                diagonal[2*q] += Fraction(1, 11)
                assert determinant(diagonal, bonds) != 0


def write_csv(path, columns, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        writer.writerows(rows)


def generate(problem, output):
    public = json.loads((problem / "experiment.json").read_text())
    spec = json.loads((HERE / "score_spec.json").read_text())
    target = output / "submission"
    target.mkdir(parents=True, exist_ok=True)
    values = probabilities(public["v"], public["w"])
    check_tuned_pairs(public["v"], public["w"], values)
    decisions = [("five_site", "yes"), ("copy_I", "yes"), ("copy_II", "no")]
    for stage, stage_decisions in (("submission", decisions), ("numeric", decisions[:1]), ("function", decisions[1:])):
        destination = output / stage
        destination.mkdir(exist_ok=True)
        write_csv(destination / "decisions.csv", ["case", "has_zero"], stage_decisions)
        if stage != "function":
            write_csv(destination / "probabilities.csv", ["site", "probability"],
                      zip(public["sites"], values, strict=True))
        if stage != "numeric":
            shutil.copyfile(HERE / "reference/answer.md", destination / "answer.md")
    rows = []
    for name, params in spec["transfer_cases"].items():
        values = probabilities(**params)
        check_tuned_pairs(**params, values=values)
        for index, value in enumerate(values):
            site = f"A{index // 2}" if index % 2 == 0 else f"B{(index + 1) // 2}"
            rows.append((name, site, value))
    write_csv(output / "transfer.csv", ["case", "site", "probability"], rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("problem", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    generate(args.problem, args.output)
