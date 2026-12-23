"""Construct theoretical rediscovery tasks through DAG, problem, solution, and grading stages."""

from ..core.task_path import TaskPath
from ..store import write_json
from . import _exploration, prerequisites
from ._review import read_stage_checks
from .base_constructor import TaskRejection
from .construction_plan import PUBLIC, read_public
from .research_graph import TheoreticalResearchGraph
from .staged_constructor import StagedConstructor


class TheoreticalPhysicsConstructor(StagedConstructor):
    harbor = True
    discipline = "theoretical_physics"
    graph_type = TheoreticalResearchGraph
    judgment_kind = "research_judgment"

    def __init__(self, *, audit_prerequisites: bool = False, private_criteria: bool = False,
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
            if audit_prerequisites or options.get("local_materials") or options.get("separate_columns"):
                raise ValueError("Analytic revisions use the paper alone without attachment or prerequisite stages")
            options.update(include_data=False, include_code=False, supplements=False)
        super().__init__(**options)
        self.audit_prerequisites = audit_prerequisites
        self.private_criteria = private_criteria
        if private_criteria:
            self.rubric_guide += self.private_criteria_guide

    @classmethod
    def get_parser(cls):
        parser = super().get_parser()
        parser.add_argument("--audit-prerequisites", action="store_true",
                            help="Audit input provenance privately before theory task construction")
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

    def _stage(self, task, route, activity, name, prompt, **kwargs):
        if self.audit_prerequisites and name in ("research", "public"):
            prerequisites.audit(task, model=self.model, provider=self.provider,
                                timeout=self.timeout, reasoning_effort=self.reasoning_effort)
            kwargs["inputs"] = (*kwargs["inputs"], "construct/prerequisites.json")
            prompt += prerequisites.GUIDE
        return super()._stage(task, route, activity, name, prompt, **kwargs)

    def build_problem(self, task: TaskPath) -> TaskPath:
        super().build_problem(task)
        blockers = [f for f in read_stage_checks(task)["problem"]["remaining_findings"]
                    if not f.startswith("[minor]")]
        if blockers:
            raise TaskRejection("Unresolved blocking findings after revision: " + "\n".join(blockers))
        return task

    def _prepare_public(self, task, plan, graph):
        root = task / "construct/validation/framing"
        directory = root / f"attempt_{len(list(root.glob('attempt_*'))) + 1}"
        write_json(directory / "selection.json", plan)
        framed = _exploration.frame(plan, graph, directory, model=self.model, provider=self.provider,
                                    timeout=self.timeout, reasoning_effort=self.reasoning_effort)
        write_json(directory / PUBLIC, framed)
        return read_public(directory, graph, task / "sources", False)

    research_guide = """
    Reconstruct the motivating puzzle before reading the paper as a recipe. Distinguish facts
    known in the field from the insight to connect them here. Record that connection as a
    research_judgment even if the fact itself is old. Track non-obvious choices of question,
    variables, comparison, and relevance of analogies as well as mathematical choices.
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
    public_specifics = ""
    public_guide = """
    You curate a PRIVATE starting brief. Only question, input content and asset descriptions
    reach a blind input selector. It cannot see objectives, result IDs, basis, source text or your feedback.
    Put the complete externally motivated question, intended system, quantitative reach and
    indispensable domain in question and inputs. Keep the mapping to results in objectives private.
    Start from the experimental or theoretical tension a researcher could state BEFORE knowing the
    outcome. Name the physical system, observable and required precision. Do not offer a hypothesis as
    a yes/no question. Do not name how to resolve the tension, even as a possible route. Put subgoals
    that only make sense after the discovery in the private mapping. If a method is itself the result,
    ask for a predictive construction under the external constraints without suggesting the device.
    Privately negate the main result and each novel existence or feasibility claim in turn.
    Could a researcher still pose your question verbatim? If a negative answer would contradict
    a premise or prescribed construction, restate the underlying predictive challenge without
    giving away the link. Retain the full quantitative standard, including the need to establish
    what is possible under the actual external constraints. Check each transcribed equation against the PDF with grouping, signs, dimensions and a limiting case.
    Use a single broad phenomenon to imply related targets wherever possible. Do not copy the
    paper's table of contents into question. A prior is not an invitation to select it for the solver.
    Split mixed inputs. Omit retrievable standard theory, contextual hints, suggestive notation,
    particular nondimensionalizations, worked analogies and auxiliary subgoals unless needed to
    identify the system, interpret supplied data or define the requested observable. In basis say
    what would physically change on deletion. Prefer omission in borderline cases. State only
    externally fixed comparison directions and normalizations; leave discovered ones to the solver.
    On revision, perform a local repair of each blocking passage. Remove the entire inferential cue
    even if it is factually true. Do not retain it as a hypothetical or move it into givens. Preserve
    unaffected information and the external precision. Check the revised problem from scratch.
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
    rubric_guide = """
    For the integrated response give a private point breakdown for independent pieces of
    scientific evidence adding up to 100. Do not require unpublished targets, exact auxiliary
    examples or a particular path. A different valid route reaching the same physical conclusions
    merits full credit. Distinguish a result implied by the public question from a hidden preference.
    Separate invariant predictions from numbers conditional on freely chosen boundary profiles,
    closures, parameter samples or conventions. State how to grade a quantitative alternative under
    its own declared assumptions and how to falsify it. Do not allocate points for matching an
    unannounced parameter choice, proof step or private number.
    Set method to "scientific_rediscovery". Reserve the bulk of credit for establishing the central
    inference, its quantitative consequences and validity. Specify partial credit for correct intermediate
    evidence and for unsupported final claims separately. Do not award derivation credit for repeating
    givens or naming a technique. Accept equally rigorous alternative routes and justified corrections.
    """
    answer_guide = """
    Check the private derivation against each public request. Include the actual quantitative evidence
    requested, its derivation from public inputs and enough intermediate checks to reproduce it.
    If a draft quotes a private value, independently calculate it before using it. Never substitute
    instructions to perform a calculation for the requested results or claim a computation you did not run.
    """
    derivation_guide = """
    For each private target explain how it bears on the public question. For each pivotal choice
    derive a discriminating check against the strongest plausible alternative from public constraints
    or standard physics. If indistinguishable, state the common conclusion or genuine uncertainty.
    Reconstruct the inference from the actual public files. For each essential assumption, distinguish
    given data from independently motivated choices. Test whether plausible alternatives lead to
    incompatible required answers. Never import a hidden calibration or select a branch by hindsight.
    Carry out the analysis, including the algebraic steps in the required approximation order or regime.
    For numerical claims, compute the requested values from public data and equations. Use the paper's
    results only for a subsequent cross-check. Document the method, how calibration was obtained, and
    accuracy or convergence checks where relevant. Put the computed results for the entire required
    range in deliverables so the answer writer does not need the paper. Never transcribe private tables
    as predictions or treat a fitted coefficient as a given.
    If the paper's evidence is insufficient or essential data/inputs are not publicly available, report unsuitable.
    """
