"""Build an inference task from actual experimental measurements."""
import argparse

from ..core.research import ResearchMetadata
from ..core.task_path import TaskPath
from .base_constructor import BaseConstructor, Rejection, install_grader, report_rejection
from .numeric import FORMAT

GUIDE = """
Design an experiment-data inference task using the full observations needed for the original claim.
Tables may serve as inputs if sufficient for the actual inference. Separate measured from fitted quantities.
Document extraction, precision, uncertainty, calibration and selection in the private solution. Do not fabricate
observations or treat simulated data as measurements. If the source contains insufficient measurements, explain why
and stop. Publish the usable measurements in problem/data with units and calibration inputs. Ask for physically
meaningful estimates, uncertainty or consistency tests; allow alternative analyses within defensible tolerances.
Write a reference analysis in solution/analyze.py which reads the blinded public data and independently recovers
the requested results. Keep reference numbers, paper titles and interpretation out of the public data files.
"""


class ExperimentalPhysicsConstructor(BaseConstructor):
    def __init__(self, *, include_data=True, **options):
        super().__init__(include_data=include_data, **options)

    @classmethod
    def get_parser(cls) -> argparse.ArgumentParser:
        parser = super().get_parser()
        parser.set_defaults(include_data=True)
        return parser

    @report_rejection
    def construct(self, research: ResearchMetadata) -> TaskPath | Rejection:
        with self.draft(research, "experimental_physics", "problem/data", "solution/reference",
                        required_files=("solution/analyze.py", "solution/reference/results.json")) as (task, destination):
            install_grader(task, "numeric_grade.py")
            self.author(task, GUIDE + FORMAT, "Use the paper and its measurements to construct the experimental task and reference result.")
            if not any(p.is_file() and p.stat().st_size for p in (task / "problem/data").rglob("*")):
                raise ValueError("Experimental tasks require measured data in problem/data")
        return destination
