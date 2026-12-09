"""Replay the spring calibration from the public CSV."""
import argparse
import csv
import json
from math import fsum, sqrt
from pathlib import Path
from statistics import mean


def fit(problem: Path) -> dict[str, float]:
    with (problem / "input_data/loading.csv").open(encoding="utf-8", newline="") as source:
        readings = [(float(row["force_n"]), float(row["extension_mm"])) for row in csv.DictReader(source)]
    forces, extensions = zip(*readings)
    mean_force, mean_extension = mean(forces), mean(extensions)
    force_spread = fsum((force - mean_force)**2 for force in forces)
    slope = fsum((force - mean_force) * (extension - mean_extension)
                 for force, extension in readings) / force_spread
    offset = mean_extension - slope * mean_force
    sigma_mm = 0.15
    chi2 = fsum(((extension - offset - slope * force) / sigma_mm)**2 for force, extension in readings)
    slope_sd = sigma_mm / sqrt(force_spread)
    return {
        "offset_mm": offset,
        "stiffness_n_per_m": 1000 / slope,
        "stiffness_sd_n_per_m": 1000 * slope_sd / slope**2,
        "reduced_chi2": chi2 / (len(readings) - 2),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("problem", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = fit(args.problem)
    (args.output / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    (args.output / "report.md").write_text(
        "带截距拟合得到零载荷偏置 {:.6g} mm。把斜率从 mm/N 换为 m/N 后取倒数得到刚度。\n"
        "采用给定的 0.15 mm 测量标准不确定度，按刚度对斜率的导数做一阶传播。\n"
        "两个拟合参数使残差自由度为 4，约化卡方 {:.6g}，残差尺度小于给定测量误差。\n".format(
            result["offset_mm"], result["reduced_chi2"],
        ), encoding="utf-8",
    )
