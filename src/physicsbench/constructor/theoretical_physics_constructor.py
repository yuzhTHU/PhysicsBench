"""Construct theoretical rediscovery tasks from independently justified derivations."""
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
    """
    public_guide = """
    Give starting conditions and definitions, leaving the key choice of model or asymptotic route open.
    Frame the deliverables around phenomena, limiting validity and conditions, including unresolved signs
    or orders when those are the discovery. Do not ask the solver to follow a prescribed derivation.
    """
    derivation_guide = """
    Carry out the analysis, including the algebraic steps in the required approximation order or regime.
    If a given equation contradicts the original or a new branch is not supported by the paper,
    report a public issue rather than assuming the source version or ignoring that branch.
    """

    def __init__(self, *, reasoning_effort: str = "low", **options):
        super().__init__(reasoning_effort=reasoning_effort, **options)

    @classmethod
    def get_parser(cls):
        parser = super().get_parser()
        parser.set_defaults(reasoning_effort="low")
        return parser
