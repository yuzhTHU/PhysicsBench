"""Build an independently replayable physics simulation task."""
import argparse

from ..core.research import ResearchMetadata
from ..core.task_path import TaskPath
from .base_constructor import BaseConstructor, Rejection, install_grader, report_rejection
from .numeric import FORMAT

GUIDE = """
Choose a primary simulation result whose complete physical regime and supporting evidence fit the offline budget.
Specify equations, initial/boundary conditions, units, parameter grid and random seeds when applicable. Require
simulation observables with a convergence or limiting-case check. Preserve the grid, sample size and resolution
necessary to support the claim. Put any public model inputs under problem/inputs. Write a deterministic implementation
as solution/simulate.py. It must generate the frozen observables by simulation, not hardcode them or load a private
reference. In the answer document resolution, convergence, numerical tolerances and connection to the original result.
"""


class ComputationalPhysicsConstructor(BaseConstructor):
    @classmethod
    def get_parser(cls) -> argparse.ArgumentParser:
        return super().get_parser()

    @report_rejection
    def construct(self, research: ResearchMetadata) -> TaskPath | Rejection:
        with self.draft(research, "computational_physics", "problem/inputs", "solution/reference",
                        required_files=("solution/simulate.py", "solution/reference/results.json")) as (task, destination):
            install_grader(task, "numeric_grade.py")
            self.author(task, GUIDE + FORMAT, "Construct the simulation and run it to generate the reference result.")
        return destination
