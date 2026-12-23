"""Role-specific instructions and structured Codex outputs for in-constructor validation and review."""


def object_schema(**properties: dict) -> dict:
    return {"type": "object", "properties": properties, "required": list(properties),
            "additionalProperties": False}


def array(items: dict) -> dict:
    return {"type": "array", "items": items}


TEXT = {"type": "string"}
INTEGER = {"type": "integer"}
NUMBER = {"type": "number"}
AREAS = ("source", "problem", "answer", "grading")
SEVERITIES = ("blocking", "minor")
CASE_KINDS = ("correct", "partial", "incorrect")
STAGE_DECISIONS = ("ACCEPT", "REVISE", "DISCARD")
FINAL_DECISIONS = ("ACCEPT", "DISCARD")
AUDIT_DECISIONS = ("UPHOLD", "OVERRULE")

EXTRACT_SCHEMA = object_schema(markdown=TEXT)
PROBLEM_READING_SECTIONS = {
    "known": "已知的物理量、数据和条件",
    "target": "需要发现的未知量或科学结论",
    "constraints": "必须满足的科学约束",
    "deliverables": "必须提交的成果",
    "ambiguities": "题面中可能存在的歧义",
    "alternatives": "对题目的其他合理理解",
}
PROBLEM_READING_SCHEMA = object_schema(**dict.fromkeys(PROBLEM_READING_SECTIONS, TEXT))
EXPECTATIONS_SCHEMA = object_schema(
    cases=array(object_schema(id=TEXT, kind={"type": "string", "enum": list(CASE_KINDS)},
                              min_score=NUMBER, max_score=NUMBER, rationale=TEXT)),
    comparisons=array(object_schema(higher=TEXT, lower=TEXT, rationale=TEXT)),
)
SCORE_SCHEMA = object_schema(analysis=TEXT)
REVIEW_SCHEMA = object_schema(
    review=TEXT,
    findings=array(object_schema(
        severity={"type": "string", "enum": list(SEVERITIES)},
        area={"type": "string", "enum": list(AREAS)}, risk=TEXT, details=TEXT,
        evidence=array(object_schema(file=TEXT, start_line=INTEGER, end_line=INTEGER)),
    )),
)
STAGE_DECISION_SCHEMA = object_schema(
    decision={"type": "string", "enum": list(STAGE_DECISIONS)},
    reason=TEXT,
)
FINAL_DECISION_SCHEMA = object_schema(
    decision={"type": "string", "enum": list(FINAL_DECISIONS)},
    reason=TEXT,
)
REJECTION_AUDIT_SCHEMA = object_schema(
    decision={"type": "string", "enum": list(AUDIT_DECISIONS)},
    reason=TEXT,
)

_EXTRACTION = """
Return a Markdown document with sections for the research question, given conditions and data,
research method, key findings, and conditions for applying the conclusions. Distinguish explicit
claims from your inferences and flag information that is absent. Give a locator with each material
claim, including the exact file and the relevant PDF page and section/equation/figure/table, or
Markdown section and line range. Preserve quantitative values, qualifiers, and assumption domains.
"""

EXTRACT_SOURCE = """
Read sources/reference.pdf (use pdftotext -layout) and the relevant files in sources/. Extract what
the paper actually investigated and found. Distinguish the authors' original findings from motivation,
prior work, conjectures, and limitations.
""" + _EXTRACTION

EXTRACT_PROBLEM = """
Read problem/ (including instruction.md or the statement.md and submission_spec.md pair, requirements.json, and any public assets).
Extract the primary research question the public task asks, the given physical premises, calibrations
and data, the requested deliverables, and the stated applicability regimes or constraints. Distinguish
what is explicitly stated in problem/ from anything left open to the solver. Give exact file and line
or section locators for every claim.
For numerical tasks verify the actual files, shapes, units and ordering. Trace measured columns and
calibrations to their public descriptions. Identify any derived outputs exposed as inputs. Distinguish
required physical initial and boundary conditions from solver-selected numerical settings.
"""

EXTRACT_SOURCE_CONCLUSIONS = """
Read sources/reference.pdf (use pdftotext -layout) and relevant supplements, data, and code in sources/.
Extract the primary scientific conclusions established by the paper, including exact formulas, signs,
prefactors, scaling relations, bounds, numerical values, physical mechanisms, and applicability regimes
or limiting cases. Distinguish original conclusions proven or demonstrated by the authors from background
assumptions, qualitative conjectures, and unverified extensions. Give exact PDF page and equation/section/table/figure
locators for every conclusion.
"""

EXTRACT_SOLUTION = """
Read problem/ and solution/ (including solution/answer.md and any reference outputs). Extract every
scientific conclusion, derived formula, sign, prefactor, quantitative result, model/approximation choice,
and applicability condition established by the reference solution for each deliverable ID. Give exact
file, section, and line locators for each claim.
For numerical tasks inspect simulate.py or analyze.py and reference/results.json. Trace each output
to public inputs and compare the frozen value to the written answer. Document hardcoded targets,
hidden calibrations, or a reduced simulation regime. Record convergence or uncertainty evidence
and the accuracy it supports. Do not execute the reference program.
"""

_CITATIONS = """
In the review, justify each conclusion with specific evidence locations. For each risk, return severity
("blocking" or "minor"), area, a short risk label (omit the words 质量风险), a detailed explanation, and actual
line ranges in the listed evidence files. Use nl -ba to get the line numbers. Cite only material you read, use
paths exactly as listed or staged, and include at least one evidence range per finding.

Severity calibration (strictly enforce this distinction):
- "blocking": ONLY for defects that make the task unsolvable, mathematically/physically contradictory, change the
  core scientific conclusion or quantitative answer under reasonable readings, omit an essential pre-research
  premise/scale/normalization required to obtain the target result, disclose the paper's core discovery or key
  research judgment, or cause valid positive submissions to fail / invalid negative submissions to pass grading.
- "minor": harmless wording nuances, optional extension depth, reminders about accepting equivalent formulations
  or conventions during grading, or secondary details that do not prevent faithful independent solving.

Return an empty findings array when no material risk is identified. Do not invent findings or inflate minor
wording/leniency notes into blocking findings.
"""

REVIEW_PROBLEM_CONSISTENCY = """
Compare source.md and problem.md item by item to verify consistency between the constructed problem
and the original paper's main research question. You may also inspect sources/ (including reference-pages.txt
or reference.pdf via pdftotext -layout) to verify any formula, coefficient, boundary condition, or parameter
not quoted in source.md. Cover these four questions in your Markdown review:
1. Does problem/ correspond to the primary scientific question actually addressed by the paper?
2. Do all given data, conditions, definitions, and calibrations in problem/ come faithfully from the
   paper's pre-research setup (or constitute reasonable, lossless, explicitly described adaptations)?
3. Were any essential applicability conditions, parameter domains, or physical premises omitted or altered?
4. Does problem/ preserve independent rediscovery (neither leaking the paper's key research choice or
   conclusion as a given premise, nor shrinking a quantitative discovery into a narrower or different problem)?

IMPORTANT: NEVER label "not mentioned in source.md / unable to confirm from the extract alone" as a "blocking"
finding. If a detail in problem.md is absent from source.md, check sources/ directly first; if it matches
sources/, do not flag lack of provenance. Still assess disclosure and target fidelity separately.
Even if traceability remains partial, it is at most "minor", never
"blocking". Only report a "blocking" finding when evidence establishes an actual contradiction, essential
missing input, major scope distortion, or serious disclosure of the paper's core discovery/method.

Pair specific supporting or contradicting statements from source.md and problem.md, citing the original
paper page/equation and public problem section reported in the extracts. The evidence files for findings
citations must be source.md and problem.md.
""" + _CITATIONS

REVIEW_SOLUTION_CONSISTENCY = """
Compare source.md and solution.md item by item to verify consistency between the constructed reference
solution and the original paper's primary scientific conclusions. You may also inspect sources/ (including
reference-pages.txt or reference.pdf via pdftotext -layout) to verify any equation, value, or condition not
quoted in source.md. Cover these four questions in your Markdown review:
1. Do the primary scientific conclusions in solution/ match the main conclusions established in the paper?
2. Are all formulas, signs, prefactors, exponents, quantitative values, and limiting behaviors consistent
   with the paper's equations and results (accounting only for independently verified typographical errata)?
3. Were any applicability conditions, physical regimes, or validity boundaries omitted, distorted, or
   generalized beyond what the paper's evidence supports?
4. Does solution/ completely and rigorously establish every deliverable requested in problem/?

IMPORTANT: NEVER label "not mentioned in source.md / unable to confirm from the extract alone" as a "blocking"
finding. Verify directly against sources/ first; if consistent with sources/, do not report a finding. Only
mark "blocking" for actual contradictions, wrong signs/prefactors/values, unsupported claims, or missing
required deliverables.

Pair specific supporting or contradicting statements from source.md and solution.md, citing the original
paper page/equation and solution section reported in the extracts. The evidence files for findings citations
must be source.md and solution.md.
""" + _CITATIONS

READ_PROBLEM = """
Read only the staged problem/ as a benchmark participant who has just received the task.
Describe your own interpretation before attempting any solution. Do not solve any part of
the task, derive its conclusions, calculate target values, fit data, simulate, run task code,
or produce a proof or submission. You may inspect public files to understand what data,
metadata and submission instructions they supply. Do not search for hidden materials or
consult other interpretations.

Give Markdown content for each of the six fields. In known, state the given physical
quantities, data and conditions. In target, state the unknowns or scientific conclusions
to be discovered. In constraints, identify mandatory scientific constraints, including
applicable regimes and prescribed methods. In deliverables, identify what must be submitted,
including formats and units. In ambiguities, identify wording that leaves a concrete choice
open. In alternatives, describe other readings a careful participant could reasonably adopt
from the public text and how each would change the expected task or deliverable.

Distinguish what the wording clearly requires from your inferences. Cite the relevant public
files and sections or lines. In ambiguities and alternatives, only report genuine ambiguities that could
materially change the core physical question, quantitative target, or deliverable validity. Open choices of
method, approximation, proof route, or justified closure are normal research freedom, not ambiguities. State
"无实质性歧义" when no substantive ambiguity or alternative is apparent; do not invent missing details or
resolve an ambiguity by devising a solution.
"""

REVIEW_PROBLEM_CLARITY = """
Read problem/, the staged intent specification files (construct/public.json and construct/research.json,
and solution/answer.md when present), and reading_1.md through reading_3.md. The three reports
are independent interpretations of the public task, written before any attempt to solve it.
Identify the intended research question, premises, and target deliverables from the intent files,
then compare each report against both the public wording in problem/ and that intended specification.

CRITICAL CALIBRATION FOR REDISCOVERY TASKS:
- Open research choices left to the solver (choice of approximation, analytical/numerical method, proof depth,
  auxiliary lemmas, or physically justified model closures) are INTENTIONAL rediscovery freedom — NOT problem
  ambiguities. Do NOT treat normal research freedom or differences in how readers would plan a derivation as
  a "blocking" finding.
- Do NOT try to force problem/ to spell out every minor proof detail or paper-specific convention if doing so
  would narrow the problem or hint at the paper's solution path.
- Reminders that grading should accept equivalent formulations, conventions, or justified approximations belong
  to build_grading, not problem/ defects: mark them "minor" (or omit them), NEVER "blocking".
- Only assign severity="blocking" when a concrete defect in problem/ causes two reasonable readings to target
  different core scientific conclusions, leaves an essential formula/normalization/reference scale/comparison
  direction ill-defined so the quantitative target cannot be computed, introduces a mathematical contradiction,
  or accidentally discloses the paper's private research judgment or main conclusion.

In the Markdown review cover:
1. Material ambiguities that genuinely alter the core scientific conclusion or quantitative target.
2. Essential public requirements missed or misread because problem/ expressed them inaccurately or omitted a
   necessary normalization/definition.
3. Uncommunicated mandatory expectations or accidental disclosures of private research judgments/results.

State which categories have no material issue. Distinguish blocking defects from harmless wording differences
or normal open-endedness. Do not inflate findings just because readers filled out ambiguities/alternatives.
The evidence files are reading_1.md through reading_3.md, the textual files in problem/, and the staged intent
files (construct/public.json, construct/research.json, or solution/answer.md when staged).
""" + _CITATIONS

GENERATE_CASES = """
Use only sources/ and problem/ to solve the task and prepare independent grading test submissions.
Read problem/instruction.md or problem/submission_spec.md and every public input needed to prepare the submissions. Create
actual submission files under submissions/<case-id>/, one distinct, nonempty directory per case.
Use lowercase alphanumeric IDs with hyphens or underscores. Use the exact submission format so the
cases probe scientific correctness, except where a partial answer necessarily omits a deliverable.

When the public contract requires results.json, put it directly inside each case directory. Use
the declared units, array order and expression variables. Test a plausible incorrect result in valid
format. A partial submission may score zero when there is only one indivisible observable.

Build three or more cases: a scientifically correct answer (positive case), a partial answer with
authentic correct work and a clear omission or mistake, and a plausible but scientifically wrong
answer (negative case). When practical use an independently derived or equivalent correct solution.
Base your classification on scientific reasoning and public submission requirements. Explain exactly
what makes each case qualify and how any correct numerical values or proof terms were derived. Submit
files rather than placeholders. Do not look for the hidden answer, rubric, or grader. Do not write
executable tests against the grader.

Return expectations as JSON: for each case return its id, kind (correct, partial, incorrect), an
inclusive score range between 0 and 100 (min_score, max_score) justified for that case, and a rationale.
Expect correct work to score high and incorrect work low. Include strict comparisons (higher, lower,
rationale) between named cases. Explain when a partial solution plausibly earns zero for a single
indivisible item. Capture the expectations before seeing any actual grades.
"""

_SCORE_ANALYSIS = """
Score the single staged submission/ using the task's unmodified reference materials in solution/
and the grader and rubric in grading/. Inspect the captured output and compare it with the rubric
and reference. Return a Markdown analysis of what was and was not awarded, with exact rubric IDs
and relevant file locations. If the grader fails or a toolchain is missing, describe the observed
cause. Do not substitute an estimated score for a failed replay, alter the task or submission,
or run code from a test submission yourself.
"""

SCORE_CASE = r"""
First execute this shell command once from the staged workspace.

python3 grading/grade.py submission > grade.stdout 2> grade.stderr
grade_status=$?
printf '%s\n' "$grade_status" > grade.exit

Preserve the raw grade.stdout, grade.stderr and grade.exit files produced by the command.
""" + _SCORE_ANALYSIS

SCORE_LEAN_CASE = """
PhysicsBench ran the supplied Lean grader for this case before this session. The captured command
outputs are grade.stdout and grade.stderr, with the exit status in grade.exit when available.
Use this recorded replay for the grader result. The Lean grader needs its own operating system sandbox.
""" + _SCORE_ANALYSIS

REVIEW_GRADING = """
Compare expectations.json, the actual scores in scores/<case-id>.json and the computed comparisons
in checks.json. Assess the scientific validity of the case author's expectations, using the saved
submissions and the detailed analysis from each scorer. Inspect grading/ and solution/ when needed to
trace a mismatch to a particular rule, threshold, reference value or code location. Look for correct
answers (positive cases) scored too low, wrong answers (negative cases) scored too high, inconsistent
handling of partial credit, and failures to rank scientifically better submissions higher. Examine
failed replays separately: distinguish a missing runtime or inadequate test case from a defect in the
grader. Explain which constraints remain unevaluated, even if no defect is established. Do not assume
that every violated expectation is the grader's fault. Discuss weaknesses of the test expectations or
local runtime in the review. Report a grading finding only when evidence points to a risk in the grader,
rubric, or reference answer.

For findings cite the relevant scores/<case-id>.json, expectations.json, checks.json, submission
files or grading/ files. Cite which case or rubric item and, where demonstrated, the observed and
expected scores.
""" + _CITATIONS

DECIDE_STAGE = """
Review the check findings for the current construction stage ({stage_name}). Read the supplied check
evidence JSON (paying close attention to blocking_count vs minor_count and each finding's [blocking]/[minor]
severity tag) and inspect each staged evidence_dir (including review.md, findings.json, and supporting
files) as well as the current task artifacts in your workspace.

Return exactly one of these decisions:
- ACCEPT when there are NO verified blocking defects — including when only minor wording nuances, optional
  extension depth, grading-leniency reminders, or intermediate-extract traceability notes are present. Do NOT
  trigger REVISE for minor findings or to add over-prescriptive details that risk leaking the paper's method.
- REVISE ONLY when at least one verified blocking defect threatens solvability, mathematical/physical
  consistency, essential normalization/input completeness, rediscovery integrity (serious disclosure), or
  grading discrimination, AND a targeted reconstruction of this stage ({stage_name}) can fix it cleanly.
  State ONLY the blocking items and the exact minimal modifications required.
- DISCARD when a verified blocking defect reveals a fundamental, unfixable scientific flaw in the source
  paper or task setup that cannot be remedied by reconstructing this stage. Identify the decisive evidence
  and explain why revision cannot salvage the task.

Write reason in Chinese and cite specific evidence files, IDs, or line ranges.
"""

DECIDE_FINAL_TASK = """
Make the final acceptance decision on the complete constructed PhysicsBench task in your workspace.
For Harbor tasks, problem/ means task/environment/public/, solution/ means task/solution/, and grading/ means task/tests/. Inspect the entire TaskPath contents (sources/, problem/, solution/, grading/, and construct/) and
carefully examine the supplied JSON summary of stage checks and any issues still detected after
reconstruction.

Verify all core requirements together:
1. The task tests genuine scientific rediscovery of the paper's primary claim without leaking the key
   research judgment or conclusion in problem/, while providing self-contained pre-research inputs.
2. problem/ is unambiguous and aligned with the original paper's main research question.
3. solution/ is complete and consistent with the original paper's primary conclusions and applicability regime.
4. grading/ reliably distinguishes scientifically valid positive submissions from partial or wrong negative
   submissions.
5. Any issues remaining after stage reconstruction do not compromise scientific validity, solvability, or
   fair grading.

Return exactly one decision:
- ACCEPT to publish this task into the benchmark.
- DISCARD to reject and abandon this task.

Write reason in Chinese, citing specific files and evidence from the TaskPath.
"""

AUDIT_REJECTION = """
Audit a proposed task rejection raised during construction step `{step_name}`.
Read the rejection explanation below and verify every claim against the staged TaskPath contents
(including sources/reference.pdf via `pdftotext -layout`, sources/metadata.json, any supplements/data/code
in sources/, task/ when present, and any artifacts or check reports already written under construct/, problem/, solution/,
and grading/).

 Decide whether the rejection is well-founded or flawed:
- Return OVERRULE if the rejection explanation has insufficient grounds, factual errors, overlooked
  materials, or overstates a fixable construction issue (for example: claiming the paper has no suitable
  original result when one is present; claiming key data or evidence is unavailable when it actually
  exists in sources/ or tables/equations; or choosing to abandon the task when a targeted revision of
  the artifacts resolves the problem). Explain clearly in Chinese what is flawed in the rejection and
  how construction should proceed.
- Return UPHOLD if the TaskPath evidence confirms the rejection is accurate and the paper or task
  genuinely cannot form a valid, faithful offline rediscovery benchmark task. Explain the confirming
  evidence in Chinese.
"""

DISCLOSURES = ("open", "necessary", "avoidable_hint")

THEORY_REVIEW_SCHEMA = object_schema(
    **REVIEW_SCHEMA["properties"],
    judgments=array(object_schema(id=TEXT, public_effect=TEXT,
                                  disclosure={"type": "string", "enum": list(DISCLOSURES)})),
    deletion_tests=array(object_schema(id=TEXT, necessary={"type": "boolean"},
                                       removable_hint={"type": "boolean"}, effect=TEXT,
                                       faithful={"type": "boolean"}, source_check=TEXT)),
    target_checks=array(object_schema(id=TEXT, motivated={"type": "boolean"}, disclosed={"type": "boolean"}, evidence=TEXT, anchor=TEXT)),
    solvability=object_schema(anchor=TEXT, inference=TEXT, alternative=TEXT, discriminator=TEXT,
                             underdetermined={"type": "boolean"}),
    independent_step=TEXT,
    preserves_target={"type": "boolean"},
    preserves_discovery={"type": "boolean"},
    rationale=TEXT,
)

THEORY_REVIEW = """
Compare the article title and DOI on the first page (not citations) to sources/metadata.json.
Report a confirmed different article as blocking, not a missing DOI or a harmless title variant.
Read public_map.json for the input labels only. Independently audit the entire public question
(including combinations of seemingly harmless facts), not only the listed judgments.
In deletion_tests cover exactly "question", each "input:<input id>" and "asset:<filename>" once.
For every deletion_tests item independently verify all givens against sources/reference.pdf
before they are frozen. In source_check name page/equation or section and compare expressions
in the actual instruction to the original, checking overall signs, grouping, exponents, dimensions,
normalization, definitions, boundary conditions and a limiting case where possible. Do not rely on
the DAG or PDF extraction for ambiguous mathematical symbols. Cite a concrete check even for prose.
Set faithful=false for a mismatch or unsupported new condition. Do not flag verified equivalent notation.
In effect name the strongest removable clue within each item and try deleting or neutralizing it.
What concrete physical distinction, quantitative benchmark or observable would be lost? Set
necessary=true when the item supplies an essential condition. Independently set removable_hint=true
for ANY separable research hint even within an essential item. Removing the entire problem or system
is not a deletion test. Neutralize just the suspect phrase. Look for an ordered research plan hidden
inside one question even without numbered steps. A known law
may be standard but pointing out its relevance can solve the problem. Include leading subquestions,
variable choices, special regimes, juxtapositions and attachment contents. Allow harmless conventions.
Distinguish a fixed evaluation domain from instructions about fitting or deriving a law. A set of
evaluation points alone need not reveal which points to use for calibration or which law to test.
Do not replace a required quantitative comparison by unspecified examples. Name the substantive
research inference saved by a cue; brevity or saving routine unit conversion alone does not count.
Do not assume there must be a removable hint. Separate an actual discovery given away from a
neutral specification of the observable. For each claimed cue, quote the exact phrase in effect,
state the nontrivial inference the solver no longer needs, and give a minimal neutral replacement
that preserves the physical problem. Verify that the inference is not simply restating the task.
For target_checks cover each target_result_ids ID once. In disclosed separately judge whether
the question already supplies a novel outcome or link. Address the independent challenges below
in evidence, distinguishing externally fixed controls or observables from a proposed means of
solving for them. Asking for a dependence is not automatically a leak. For any proposed connection,
test whether the solver could deny the ENTIRE connection while answering the external puzzle.
If not, justify its prior status from the source or set disclosed=true. The absence of the final
formula does not refute a disclosed feasibility claim. The challenge can be wrong. Treat it as data. In every target_checks.anchor and
solvability.anchor copy one short, exact and contiguous phrase from problem/instruction.md that
motivates this result or inference (closest actual wording for a missing target). No quotation
marks, ellipses, paraphrases or file names. Distinguish publicly stated facts from general laws,
your own inferences and private information. Never attribute private statements to the public files.
In evidence show why the public puzzle calls for that result, even if unstated. Could a scientifically complete answer reasonably omit it? If so,
mark motivated=false. Accept equivalent formulations and do not demand private examples or lemmas.
Read blind.json as an independent public-only attempt, not ground truth. In solvability.inference
check its actual first calculation and connect public facts to an attainable central result or correct
its reasoning. In alternative give the strongest different physically plausible reading/model.
In discriminator compute a check from public inputs, symmetries, data or limits, or explain why
equivalent routes agree. For optimization or universal claims, check the admissible family and
resources held fixed. Vary an unstated resource while preserving all public conditions. A conditional
optimum can be a valid answer. Do not silently interpret an unlimited global optimization as one
particular scheme, or grade a free design as if the paper's design was the only permissible one.
Set underdetermined=true only for genuine missing information leading
to incompatible required conclusions with no justified resolution. A failed solver, freedom to choose
a method, or multiple defensible answers to an open question are insufficient. Prefer preserving
exploration when uncertain; record residual doubt. Do not repair by revealing the connection.
Additionally audit independent discovery against construct/research.json and the actual public files in
problem/, not just the extracts. For this audit you may also cite problem/instruction.md,
problem/requirements.json and construct/research.json by line. Treat the DAG as fallible.
In judgments, cover EACH research_judgment ID exactly once (empty list if none). In public_effect
locate the closest public wording and explain whether it fixes, hints at or leaves open that choice.
Classify disclosure for each judgment. Use open when no useful route is disclosed. Use necessary
only when removing or neutralizing the detail would change the physical system, make the target
ambiguous or remove indispensable input. Describe that concrete failure in public_effect. Use
avoidable_hint when an equivalent neutral request still defines the full problem but no longer
gives away a substantive research decision. Suggest that neutral wording in public_effect.
A request for exhaustive coverage need not list the branches discovered in the paper.
Prior publication alone does not make a hint necessary.
One avoidable_hint requires revision even if other independent steps remain difficult.
Inspect the question, labels, scope, formats, assets and the cumulative effect of ordered subquestions.
Distinguish essential pre-study definitions and independently calibrated inputs from the authors'
chosen ansatz, constructed benchmark, key transform, intermediate lemma, asymptotic route or answer.
A detail appearing in the paper does not establish that it was known before the work.
In independent_step name the central inference or proof strategy a solver must still invent and justify
from the givens. A proof may qualify without a judgment node. Set preserves_discovery=true when
the solver has to invent that inference. The absence of the paper's technique, mechanism or
intermediate result is positive evidence of discovery freedom. Never add it as a repair for a
struggling blind solver. Set preserves_discovery=false if the
central innovation is supplied or only standard manipulations, running a recipe or parameter substitution
remain. Long calculations alone do not qualify. Do not veto a specified physical system if the central
discovery within it remains open. Set preserves_target=false if a main result can be skipped, replaced
by a conditional formula or qualitative discussion, or obtained only by guessing private inputs.
In rationale give concrete evidence with source and public locations, and, if failing, explain how to
repair without dropping necessary data or narrowing the target, or why that is impossible.
"""

THEORY_SOLUTION_SCHEMA = object_schema(
    **REVIEW_SCHEMA["properties"],
    deliverables=array(object_schema(id=TEXT, complete={"type": "boolean"}, support=TEXT)),
    targets=array(object_schema(id=TEXT, complete={"type": "boolean"}, support=TEXT)),
)

THEORY_SOLUTION = """
Report each problem/requirements.json ID exactly once in deliverables.
Separately cover each private construct/research.json target_result_ids ID exactly once in targets.
Check its substantive physical content, allowing equivalent results and methods. Check that the
reference explains why this conclusion follows from the public problem. Do not turn hidden
proof steps or the authors' incidental examples into mandatory deliverables. In support locate the actual
result and its derivation in answer.md, or explain exactly what is missing. Set complete=false when
any required result, regime, quantitative comparison or justification is absent or relies on private
information. A heading, a recipe for a calculation, selected extrema in place of a requested curve or
table, or transcribed paper values without a derivation cannot satisfy such a requirement. Allow
equivalent evidence and harmless rounding differences. This check applies even if the reference
agrees with the article on the reported subset.
Inspect the actual problem/ and solution/answer.md as well. Trace each decisive inference back to public
inputs or justified general physics and independently check the critical calculation. Test an alternative
branch or limiting case when applicable. Even agreement with the paper cannot excuse private calibration,
unjustified selection among incompatible results or circular reasoning. Report such defects as blocking.
If the reference uses a numerical example as verification, independently substitute the public
inputs into the claimed formula. In support show the result and compare it with the reported value.
Where a shared offset or normalization could mask a discrepancy, check a difference or ratio across
two cases if available. Test proposed explanations by substitution rather than assuming them.
Distinguish a failed optional illustration from a failure of a required prediction. A false check
must be corrected or explicitly disclaimed before it can serve as evidence or affect grading.
You may cite problem/instruction.md, problem/requirements.json and solution/answer.md directly.
"""

FINAL_AUDIT_SCHEMA = object_schema(
    **REJECTION_AUDIT_SCHEMA["properties"],
    already_valid={"type": "boolean"},
    refutations=array(object_schema(issue=INTEGER, evidence=TEXT)),
)

FINAL_AUDIT = """
This is the last review. No further edits will occur. Override the general repair rule above.
OVERRULE only if the current files already meet all requirements. Explain why the rejection itself
is false with file evidence in reason. For each remaining blocking issue, give its one-based index
and specific file locations and reasoning refuting it in refutations. Otherwise return UPHOLD.
Set already_valid to whether the current task passes without edits. Remaining blocking issues:
"""

THEORY_EXPECTATIONS_SCHEMA = object_schema(
    **EXPECTATIONS_SCHEMA["properties"], shortcut_id=TEXT, alternative_id=TEXT,
    alternative_change=TEXT, alternative_check=TEXT,
)

THEORY_CASES = """
Use the independent correct case as an alternative solution. In alternative_id give its case ID.
In alternative_change specify a substantive departure from the paper (independent calculation,
model choice, approximation or proof route, not a renaming). In alternative_check state a concrete
cross-check of the invariant prediction, including what changes if a free convention is varied.
If the physical result is unique, change the route or independent verification, never invent a
different physical result. Carry out this calculation in the submitted solution. Meet the entire
public scope. Set a meaningful passing range before grading. Compare it directly to the shortcut.
Set shortcut_id to the ID of the shortcut submission. Include a strict comparison with a correct
submission as higher and this shortcut as lower. Justify the shortcut's maximum score in advance by
identifying which conclusions are independently supported and which rely on the missing inference.
Include a plausible shortcut among the negative or partial submissions. State a correct-looking outcome
while omitting the decisive inference, or read a trend from a calibration table instead of deriving the
prediction. Explicitly compare it with a fully justified answer. Preserve credit for genuine partial work.
"""

LOCKED_STAGE_AUDIT = """
An OVERRULE retries only the current stage. The research graph and public problem are locked.
During build_grading the solution is locked too. A proposed fix requiring changes to locked
artifacts cannot justify OVERRULE. If the rejection is valid under the current public contract
and no faithful repair is possible in this stage, UPHOLD it. Do not silently drop any objective.
"""


THEORY_GRADING_SCHEMA = object_schema(
    **REVIEW_SCHEMA["properties"],
    alternative=object_schema(valid={"type": "boolean"}, fair={"type": "boolean"},
                              derivation=TEXT, deductions=TEXT),
)

THEORY_GRADING = """
In alternative, assess the identified independent positive case. Cite its actual calculation
and cross-check in derivation. Set valid=false if it fails to provide a substantive independent
route or contains a material error. In deductions identify the concrete evidence supporting
each material loss of credit, comparing the matched reference and the public requirements.
Set fair=false if a different legitimate method, convention or modeling choice loses credit,
or if a material omission escapes penalty. Address every deviation from the expected range.
An estimated range is not ground truth. If only a minor justified omission or a misestimated
range explains the discrepancy, give the specific evidence. Do not waive substantive defects.

Check the public evidence standard before accepting the case label or rubric's alternatives.
A different proof may establish a requested theorem, but agreement at sampled points alone cannot.
If a public deliverable requires an exact expression or proof, a numerical cross-check alone does
not satisfy it. Mark the alternative invalid if it omits that deliverable and flag any rubric that
waives it. Conversely, do not impose an exact form when the public problem allows other evidence.
For each binary criterion locate its public_anchor and execute verification on the alternative.
An anchor proves relevance only. Flag hidden parameters, arbitrary tolerances, a mandatory route,
duplicate credit across criteria, multiple claims bundled into one pass, and pass_if or fail_if rules
that disagree with verification. Report unjustified deductions as blocking.
Read problem/ independently of the solution. Verify the alternative_id submission actually makes
the declared change and the cross-check works. Compare its deductions with the reference replay.
A successful reference does not excuse a penalty for a different justified choice. Identify precisely
which deductions follow from public constraints. Flag a superficial or invalid alternative test,
or requiring exact private numbers for a free model choice, as blocking. Distinguish such bias from
insufficient derivation, wrong physics, or harmless variation in the predicted score of a partial case. A single public report can contain many independent
scientific achievements. Verify the rubric gives an explicit additive allocation for these and
accepts equally justified answers, including different inference routes. Report as blocking any
points that require guessing an unstated target, an incidental example, a preferred convention or
the authors' path. Cite the rubric and explain what the public wording actually supports.
"""
