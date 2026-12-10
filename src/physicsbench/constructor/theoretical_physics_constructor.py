"""Construct rediscovery tasks assessed by the Lean 4 kernel."""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

from ..core.research import ResearchMetadata
from ..core.task_path import TaskPath
from ..store import write_json
from .base_constructor import BaseConstructor, Rejection, install_grader, report_rejection

GUIDE = """
Choose a central original theoretical result established in the body of the paper. Give the solver the physical setup,
regime, governing principles, conventions, and what must be derived. Make the mathematical translation explicit.
Require physically meaningful consequences; expose assumptions at the level of the original model, never assume the
conclusion. Preserve its full regime or establish a lossless equivalence in the scored proof. A derivation or a proof
of necessity and sufficiency is welcome. For rediscovery, leave the principal physical law or threshold to be supplied by the solver. A useful public
Lean interface is an existential over a response function or coefficient whose arguments are restricted to the
available controls; characterize it by the governing relations. Do not publish its closed form anywhere in problem/
or Challenge.lean. Avoid unconstrained witnesses or a predicate that can merely repeat the model. Intermediate
lemmas with a given statement may be graded for their derivation. Avoid padding the rubric with arithmetic.
There is no example task to imitate.

Only write problem/statement.md and problem/submission_spec.md for the solver. In grading/Challenge.lean write imports,
definitions and one closed proposition per criterion, in the root namespace: def <rubric_id> : Prop := ...
Use the supplied library version (grading/environment.json); import a relevant PhysLean or Physlib module and suitable
Mathlib modules that are available in the declared project. No solutions, private citations, custom axioms, sorry,
new syntax or executable commands in Challenge.lean. The host appends this exact public interface to submission_spec.md.
In submission_spec.md explain how to supply one UTF-8 file <id>.lean per criterion. Each file is a single Lean term
(usually 'by ...') proving that proposition, with no imports or top-level declarations. The grader accepts arbitrary
kernel-checked proofs with only the standard classical axioms and scores each independently.
Write solution/reference/<id>.lean for all criteria, solution/answer.md and grading/rubric.json. Source locators
belong in the answer. scoring fields have the form {"criteria":[{"id":"...","points":...,"description":"..."}]}.
Use few genuinely distinct criteria. Preserve the supplied grade.py, proof_certificate.lean and environment.json.
Use the configured Lake checkout as needed to write the reference proofs. Leave only task artifacts in the package.
"""


class TheoreticalPhysicsConstructor(BaseConstructor):
    def __init__(self, *, lean_project: Path | None = None, **options):
        super().__init__(**options)
        self.lean_project = Path(lean_project or os.getenv("PHYSICS_BENCH_LEAN_PROJECT") or Path(sys.prefix) / "physlib").resolve()

    @classmethod
    def get_parser(cls) -> argparse.ArgumentParser:
        parser = super().get_parser()
        parser.add_argument("--lean-project", type=Path, help="Built PhysLean/Physlib Lake workspace")
        return parser

    @report_rejection
    def construct(self, research: ResearchMetadata) -> TaskPath | Rejection:
        project = self.lean_project
        if not (project / "lean-toolchain").is_file():
            raise ValueError(f"Missing Lean workspace at {project}; supply --lean-project")
        toolchain = (project / "lean-toolchain").read_text().strip()
        rev = subprocess.run(["git", "-C", str(project), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
        revision = None
        if rev.returncode == 0 and Path(rev.stdout.strip()).resolve() == project:
            revision = subprocess.check_output(["git", "-C", str(project), "rev-parse", "HEAD"], text=True).strip()
        env = dict(os.environ, PHYSICS_BENCH_LEAN_PROJECT=str(project),
                   PATH=str(Path(sys.prefix) / "bin") + os.pathsep + os.environ.get("PATH", ""))
        with self.draft(research, "theoretical_physics", "solution/reference",
                        required_files=("grading/Challenge.lean", "solution/reference/{id}.lean")) as (task, destination):
            install_grader(task, "lean_grade.py")
            shutil.copyfile(Path(__file__).with_name("proof_certificate.lean"), task / "grading/proof_certificate.lean")
            settings = {"toolchain": toolchain, "revision": revision}
            write_json(task / "grading/environment.json", settings)

            message = (f"Read the paper and construct the theoretical task now. The Lake project is {project}. "
                       "Inspect its installed .olean files if choosing imports. Preserve the published source.")
            self.author(task, GUIDE, message, env=env)
            attach_interface(task, settings)
        return destination


def attach_interface(task, settings):
    """Ship the exact Lean interface and runtime pin in the solver's submission spec."""
    from ..tasks import files_in
    files_in(task / "problem")
    spec = task / "problem/submission_spec.md"
    heading = "\n\n## Lean 形式化接口\n"
    public = spec.read_text(encoding="utf-8").partition(heading)[0].rstrip()
    if not public:
        raise ValueError("Empty submission specification")
    interface = (task / "grading/Challenge.lean").read_text(encoding="utf-8").strip()
    version = settings["toolchain"]
    revision = settings.get("revision")
    runtime = f"离线环境使用 `{version}`"
    if revision:
        runtime += f" 和 PhysLean/Physlib 版本 `{revision}`"
    spec.write_text(public + heading + "\n" + runtime + "。以下声明在提交时自动提供。\n\n```lean\n"
                    + interface + "\n```\n", encoding="utf-8")
