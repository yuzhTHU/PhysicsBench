"""Build computational rediscovery tasks with independent simulation replay."""

from .numeric import NumericRediscoveryConstructor
from .research_graph import ComputationalResearchGraph


class ComputationalPhysicsConstructor(NumericRediscoveryConstructor):
    discipline = "computational_physics"
    graph_type = ComputationalResearchGraph
    judgment_kind = "numerical_judgment"
    reference_program = "simulate.py"
    material_dir = "problem/inputs"
    research_guide = """
    Report discipline_mismatch if there is no original computational physics finding.
    Identify the full simulated physical regime and the original computational finding. Record as numerical_judgment
    a discretization, estimator, simulation algorithm, instability test or closure the investigator must choose.
    Take microscopic dynamics, physical geometry, forcing and initial/boundary conditions from the source, with units.
    Do not treat the resulting fitted equations, trajectories or phase boundaries as pre-research conditions.
    """
    public_guide = """
    Release the physical model inputs that actually defined the research conditions, including units, initial/boundary
    conditions, forcing and needed parameter ranges. Specify the quantitative observables, reproducible units and array
    ordering. Keep the mechanism, numerical approach, optimal parameter and predicted curve open. Require appropriate
    resolution or convergence evidence without imposing the paper's algorithm if another method supports the result.
    Keep the full required physical regime and problem size. If essential original simulation inputs are unavailable
    or a faithful replay is demonstrably impractical offline, report the obstacle with its source locator.
    Distinguish physical resolution, averaging windows and ensemble definitions from solver-selected grids,
    time steps and algorithms. State which conventions fix the observable without prescribing the latter.
    """
    derivation_guide = """
    Specify equations and discretization, stability/convergence checks, seeds when applicable, tolerance rationale,
    limiting behavior and the full regime. Provide a complete replayable numerical method and estimates of resource
    use. If offline reproduction needs unavailable data or an unaffordable domain/resolution, report the exact issue.
    Do not synthesize a simpler case or approximate published values by copying figures.
    """
