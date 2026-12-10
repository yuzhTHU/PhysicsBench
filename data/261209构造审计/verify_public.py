"""Replay supplied proof terms in the offline runtime using just the two public documents."""
import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path

from physicsbench.constructor import lean_grade
from physicsbench.core.public_materials import check_public_materials


def replay(problem, submission, project):
    check_public_materials(problem)
    spec = (problem / "submission_spec.md").read_text()
    instructions, _, appendix = spec.rpartition("\n## Lean 形式化接口\n")
    runtime = re.search(r"离线环境使用 `([^`]+)`(?: 和 PhysLean/Physlib 版本 `([^`]+)`)?", appendix)
    source = re.search(r"```lean\n(.*?)\n```", appendix, re.S)
    if not runtime or not source:
        raise ValueError("Public toolchain declaration or public Lean interface missing")
    named_files = set(re.findall(r"(?<![\w.])([a-z][a-z0-9_]*)\.lean\b", instructions))
    propositions = set(re.findall(r"(?m)^def\s+([a-z][a-z0-9_]*)\s*:\s*Prop\b", source[1]))
    criteria = sorted(named_files & propositions)
    if not criteria or set(criteria) != {p.stem for p in submission.glob("*.lean")}:
        raise ValueError("The public proof filenames and propositions must cover the submitted bundle")
    context = "import Lean\n" + source[1] + "\n"
    certificate = Path(lean_grade.__file__).with_name("proof_certificate.lean").read_text()
    with tempfile.TemporaryDirectory() as tmp:
        # The build helper reads only our reconstructed toolchain pin.
        (Path(tmp) / "environment.json").write_text(json.dumps({"toolchain": runtime[1], "revision": runtime[2]}))
        cmd = lean_grade.lean_command(project, Path(tmp))
        checked = {}
        for criterion in criteria:
            path = submission / (criterion + ".lean")
            def accepted(term):
                return lean_grade.verify_term(cmd, context, path.stem, term, certificate)[0]
            checked[path.stem] = {
                "reference": accepted(path.read_text()),
                "generic_assumption_rfl_trivial": accepted("by first | assumption | rfl | trivial"),
            }
    return {"task": problem.parent.name, "public_bytes": sum(p.stat().st_size for p in problem.rglob("*") if p.is_file()),
            "toolchain": runtime[1], "physlib": runtime[2], "independent_kernel_verification": True, "criteria": checked}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("problem", type=Path)
    parser.add_argument("submission", type=Path)
    parser.add_argument("--lean-project", type=Path, default=Path(os.getenv("PHYSICS_BENCH_LEAN_PROJECT", Path(sys.prefix) / "physlib")))
    args = parser.parse_args()
    print(json.dumps(replay(args.problem, args.submission, args.lean_project), ensure_ascii=False))
