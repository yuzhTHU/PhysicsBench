"""Construct theoretical rediscovery tasks through DAG, problem, solution, and grading stages."""

from .research_graph import TheoreticalResearchGraph
from .staged_constructor import StagedConstructor


class TheoreticalPhysicsConstructor(StagedConstructor):
    harbor = True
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
