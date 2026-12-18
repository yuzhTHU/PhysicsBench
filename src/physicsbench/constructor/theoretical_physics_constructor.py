"""Construct theoretical rediscovery tasks through DAG, problem, solution, and grading stages."""

from pathlib import Path

from ..core.task_path import TaskPath
from .construction_plan import CASES, DERIVATION, PUBLIC, RESEARCH, RUBRIC
from .research_graph import TheoreticalResearchGraph
from .staged_constructor import StagedConstructor


class TheoreticalPhysicsConstructor(StagedConstructor):
    discipline = "theoretical_physics"
    graph_type = TheoreticalResearchGraph
    judgment_kind = "research_judgment"
    research_guide = """
    A research_judgment is a model, choice of method or approximation to be justified by the solver.
    Record why the authors could make that choice and what evidence was available before making it.
    The task should recover the full primary theory result and its physical domain.
    If the article type is unsuitable for a theoretical physics rediscovery task, report out_of_scope.
    """
    public_guide = """
    Give starting conditions and definitions, leaving the key choice of model or asymptotic route open.
    Frame the deliverables around phenomena, limiting validity and conditions, including unresolved signs
    or orders when those are the discovery. Do not ask the solver to follow a prescribed derivation.
    """
    derivation_guide = """
    Carry out the analysis, including the algebraic steps in the required approximation order or regime.
    If the paper's evidence is insufficient or essential data/inputs are not publicly available, report unsuitable.
    """

    def __init__(self, *, reasoning_effort: str = "low", **options):
        super().__init__(reasoning_effort=reasoning_effort, **options)

    @classmethod
    def get_parser(cls):
        parser = super().get_parser()
        parser.set_defaults(reasoning_effort="low")
        return parser

    def build_dag(self, task: TaskPath) -> TaskPath:
        """Organize the paper into a research DAG in construct/research.json, or raise a rejection."""
        self._author_dag(task)
        return task

    def build_problem(self, task: TaskPath) -> TaskPath:
        """Determine public.json, build problem/, check clarity & main-question consistency, and review/revise."""
        val_root = task / "construct/validation/problem"
        return self._verify_and_optionally_revise(
            task,
            stage_key="problem",
            step_name="build_problem",
            val_root=val_root,
            task_artifacts=("problem", PUBLIC, RESEARCH),
            draft_paths=(PUBLIC,),
            author_fn=lambda directions="", seed_drafts=None: self._author_problem(
                task, directions=directions, seed_drafts=seed_drafts,
            ),
            check_fn=lambda attempt_dir: self.reviewer.check_problem(task, Path(attempt_dir)),
        )

    def build_solution(self, task: TaskPath) -> TaskPath:
        """Determine derivation route, build solution/, check conclusion consistency, and review/revise."""
        val_root = task / "construct/validation/solution"
        return self._verify_and_optionally_revise(
            task,
            stage_key="solution",
            step_name="build_solution",
            val_root=val_root,
            task_artifacts=("problem", "solution", DERIVATION),
            draft_paths=(DERIVATION, "solution/answer.md"),
            author_fn=lambda directions="", seed_drafts=None: self._author_solution(
                task, directions=directions, seed_drafts=seed_drafts,
            ),
            check_fn=lambda attempt_dir: [
                self.reviewer.check_solution_consistency(task, Path(attempt_dir) / "solution_consistency")
            ],
        )

    def build_grading(self, task: TaskPath) -> TaskPath:
        """Determine positive/negative cases, build grading/, check discrimination ability, and review/revise."""
        val_root = task / "construct/validation/grading"
        return self._verify_and_optionally_revise(
            task,
            stage_key="grading",
            step_name="build_grading",
            val_root=val_root,
            task_artifacts=("problem", "solution", "grading", CASES),
            draft_paths=(CASES, RUBRIC),
            author_fn=lambda directions="", seed_drafts=None: self._author_grading(
                task, directions=directions, seed_drafts=seed_drafts,
            ),
            check_fn=lambda attempt_dir: [
                self.reviewer.check_grading_correctness(task, Path(attempt_dir) / "grading_correctness")
            ],
        )
