"""Construct theoretical rediscovery tasks through DAG, problem, solution, and grading stages."""

from .research_graph import TheoreticalResearchGraph
from .staged_constructor import StagedConstructor


class TheoreticalPhysicsConstructor(StagedConstructor):
    harbor = True
    discipline = "theoretical_physics"
    graph_type = TheoreticalResearchGraph
    judgment_kind = "research_judgment"

    def __init__(self, *, private_criteria: bool = False,
                 analytic_revisions: bool = False, reselect_derivation: bool = False,
                 extra_cycles: int = 0, **options):
        if extra_cycles < 0 or (extra_cycles and not analytic_revisions):
            raise ValueError("Extra cycles require analytic revisions and a nonnegative count")
        self.extra_cycles = extra_cycles
        if reselect_derivation and not analytic_revisions:
            raise ValueError("Derivation reselection requires analytic revisions")
        self.reselect_derivation = reselect_derivation
        self.analytic_revisions = analytic_revisions
        if analytic_revisions:
            if options.get("local_materials") or options.get("separate_columns"):
                raise ValueError("Analytic revisions use the paper alone without attachment or prerequisite stages")
            options.update(include_data=False, include_code=False, supplements=False)
        super().__init__(**options)
        self.private_criteria = private_criteria
        if private_criteria:
            self.rubric_guide += self.private_criteria_guide

    @classmethod
    def get_parser(cls):
        parser = super().get_parser()
        parser.add_argument("--private-criteria", action="store_true",
                            help="Split the integrated report into private, independently scored criteria")
        parser.add_argument("--extra-cycles", type=int, default=0,
                            help="Additional analytic cycles after the standard 12, retaining review feedback")
        parser.add_argument("--reselect-derivation", action="store_true",
                            help="On missing data, try one independent primary theoretical contribution")
        parser.add_argument("--analytic-revisions", action="store_true",
                            help="Use structured, checkpointed revisions for self-contained theory PDFs only")
        return parser

    def construct(self, research):
        if not self.analytic_revisions:
            return super().construct(research)
        from .theory_revision import Revision, checkpoint_dir

        return Revision(self, checkpoint_dir(self, research), extra_cycles=self.extra_cycles).build(research)

    private_criteria_guide = """
    Use separate private criteria with unique IDs. Each has the six common fields plus
    requirement_id="response" and decision="binary" or "judgment". For binary criteria only,
    add four strings: pass_if, fail_if, public_anchor (exact continuous quote of the public
    observable or condition, at least four characters from problem/instruction.md), and verification
    (an executable-by-hand comparison using public inputs or the submission's own predictions).
    First inventory what the solver actually receives. Treat every constant only in the reference
    as private. Never require a paper-specific closure, fitted number, lifetime, calibration or
    parameter unless independently determined by explicit public data. For conditional predictions,
    recompute under the solver's justified assumptions. For example, check a diffusion length
    against the solver's own diffusivity, dimension and lifetime rather than a private length.
    If no model-independent verification is possible, use judgment. Split unrelated checks.
    Prefer small, independent checks of a single physical consequence, e.g. a residual on
    substitution into a governing equation, a boundary value, units, a derivative checked by
    a finite difference, a normalization or a symmetry. Test what follows from the answer
    under its declared assumptions. Allow a demonstrably valid generalization that lacks
    a special symmetry or factorization of the reference. Explicitly try a competing model
    before writing fail_if. Do not copy the weighting or grouping of draft scoring cases.
    A single failure must not erase unrelated achievements. Never reward trivial restatements.
    Specify a decisive equation, limiting case, sign, conservation test or comparison, applicable
    assumptions, equivalent forms and a concrete failing case. Justify tolerances from public
    precision or uncertainty. Set partial_credit to all or nothing for these checks.
    Aim for more than 50 points on such checks where scientifically justified. Never invent
    a threshold, expose a route, score a hidden subproblem or relabel judgment to meet this aim.
    Use judgment for modeling choices or qualitative reasoning with explicit partial credit.
    Guard against duplicate credit: a joint limit must test new uniformity beyond the individual
    limits. Verify the total still rewards the central discovery more than routine checks.
    """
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
