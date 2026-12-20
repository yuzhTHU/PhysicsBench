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
    Separate the independently specified physical system from an ansatz introduced to solve it.
    Include nontrivial proof strategies and reductions, even when the paper calls them definitions.
    Never promote a derived relation or a fitted benchmark to a prior just to make a task solvable.
    Identify the hardest indispensable inference in the primary result and its non-obvious consistency
    checks. A routine application of a known formula is not an independent research target.
    The task should recover the full primary theory result and its physical domain.
    If the article type is unsuitable for a theoretical physics rediscovery task, report out_of_scope.
    """
    public_guide = """
    Give starting conditions and definitions, leaving the key choice of model or asymptotic route open.
    Frame the deliverables around phenomena, limiting validity and conditions, including unresolved signs
    or orders when those are the discovery. Do not ask the solver to follow a prescribed derivation.
    Put givens only in documented inputs/assets. Do not smuggle them into the question or scope.
    Ask for the final observable or theorem and its physical domain. Omit the paper's decomposition
    into intermediate questions, named techniques, diagnostic examples, proof cases and hinted outcomes
    unless independently required to define the target. Audit even the IDs and format strings.
    Try replacing each prescribed case split by a neutral request for a complete classification.
    Keep a split only if the solver otherwise cannot determine which physical systems to study.
    Remove cues to individual research decisions even when other difficult steps remain.
    Keep all indispensable prior inputs. If preserving the full result requires revealing the central
    innovation, guessing hidden parameters, or replacing a numerical prediction by a parametric answer,
    check the sources for independent inputs first. If impossible, write construct/public.json as
    {"unsuitable":"unsolvable","reason":"specific conflict","source_locator":"page and equation"}.
    Choose the appropriate category from missing_open_data, insufficient_evidence or unsolvable.
    """
    rubric_guide = """
    Set method to "scientific_rediscovery". Reserve the bulk of credit for establishing the central
    inference, its quantitative consequences and validity. Specify partial credit for correct intermediate
    evidence and for unsupported final claims separately. Do not award derivation credit for repeating
    givens or naming a technique. Accept equally rigorous alternative routes and justified corrections.
    """
    derivation_guide = """
    Reconstruct the inference from the actual public files. For each essential assumption, distinguish
    given data from independently motivated choices. Test whether plausible alternatives lead to
    incompatible required answers. Never import a hidden calibration or select a branch by hindsight.
    Carry out the analysis, including the algebraic steps in the required approximation order or regime.
    If the paper's evidence is insufficient or essential data/inputs are not publicly available, report unsuitable.
    """
