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
Read problem/ (including statement.md, submission_spec.md, requirements.json, and any public assets).
Extract the primary research question the public task asks, the given physical premises, calibrations
and data, the requested deliverables, and the stated applicability regimes or constraints. Distinguish
what is explicitly stated in problem/ from anything left open to the solver. Give exact file and line
or section locators for every claim.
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
"""

_CITATIONS = """
In the review, justify each conclusion with specific evidence locations. For each risk, return area,
a short risk label (omit the words 质量风险), a detailed explanation, and actual line ranges in the
listed evidence files. Use nl -ba to get the line numbers. Cite only material you read, use paths
exactly as listed or staged, and include at least one evidence range per finding. Return an empty
findings array when no risk is identified. Do not invent a finding to fill the array.
"""

REVIEW_PROBLEM_CONSISTENCY = """
Compare source.md and problem.md item by item to verify consistency between the constructed problem
and the original paper's main research question. Cover these four questions in your Markdown review:
1. Does problem/ correspond to the primary scientific question actually addressed by the paper?
2. Do all given data, conditions, definitions, and calibrations in problem/ come faithfully from the
   paper's pre-research setup (or constitute reasonable, lossless, explicitly described adaptations)?
3. Were any essential applicability conditions, parameter domains, or physical premises omitted or altered?
4. Does problem/ preserve independent rediscovery (neither leaking the paper's key research choice or
   conclusion as a given premise, nor shrinking a quantitative discovery into a narrower or different problem)?
Pair specific supporting or contradicting statements from source.md and problem.md, citing the original
paper page/equation and public problem section reported in the extracts. The evidence files for findings
are source.md and problem.md.
""" + _CITATIONS

REVIEW_SOLUTION_CONSISTENCY = """
Compare source.md and solution.md item by item to verify consistency between the constructed reference
solution and the original paper's primary scientific conclusions. Cover these four questions in your
Markdown review:
1. Do the primary scientific conclusions in solution/ match the main conclusions established in the paper?
2. Are all formulas, signs, prefactors, exponents, quantitative values, and limiting behaviors consistent
   with the paper's equations and results (accounting only for independently verified typographical errata)?
3. Were any applicability conditions, physical regimes, or validity boundaries omitted, distorted, or
   generalized beyond what the paper's evidence supports?
4. Does solution/ completely and rigorously establish every deliverable requested in problem/?
Pair specific supporting or contradicting statements from source.md and solution.md, citing the original
paper page/equation and solution section reported in the extracts. The evidence files for findings are
source.md and solution.md.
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
files and sections or lines. State when no substantive ambiguity or alternative is apparent;
do not invent missing details or resolve an ambiguity by devising a solution.
"""

REVIEW_PROBLEM_CLARITY = """
Read problem/, the staged intent specification files (construct/public.json and construct/research.json,
and solution/answer.md when present), and reading_1.md through reading_3.md. The three reports
are independent interpretations of the public task, written before any attempt to solve it.
Identify the intended research question, premises, and target deliverables from the intent files,
then compare each report against both the public wording in problem/ and that intended specification.
In the Markdown review cover:

1. Material ambiguities. Name each plausible interpretation, the public wording that
   permits it, which readers adopted or noticed it, and how the choice changes a scientific
   conclusion, method constraint, deliverable or evaluation of a valid submission.
2. Requirements any reader missed or misread. Identify the requirement, the affected reader
   reports and what each understood. Distinguish a public requirement the reader overlooked
   from one the public task expresses only implicitly or inaccurately.
3. Intended expectations that the public task does not communicate, or accidental disclosures
   of private research judgments/results that allowed readers to see the paper's route in advance.
   A step used by one reference derivation or an undisclosed target value is not itself a hidden
   requirement. Consider whether another scientifically valid approach should be accepted under
   the public task.

State which categories have no material issue. Agreement between the readers does not by
itself settle whether their reading matches the intended task. Distinguish actionable issues
from harmless wording differences. For each material issue, name a precise clarification or
correction needed. The evidence files are reading_1.md through reading_3.md, the textual files
in problem/, and the staged intent files (construct/public.json, construct/research.json, or
solution/answer.md when staged).
""" + _CITATIONS

GENERATE_CASES = """
Use only sources/ and problem/ to solve the task and prepare independent grading test submissions.
Read problem/submission_spec.md and every public input needed to prepare the submissions. Create
actual submission files under submissions/<case-id>/, one distinct, nonempty directory per case.
Use lowercase alphanumeric IDs with hyphens or underscores. Use the exact submission format so the
cases probe scientific correctness, except where a partial answer necessarily omits a deliverable.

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
evidence JSON and inspect each staged evidence_dir (including review.md, findings.json, and supporting
files) as well as the current task artifacts in your workspace.

Return exactly one of these decisions:
- ACCEPT when no substantive defect threatens scientific fidelity, rediscovery integrity, clarity, or
  grading discrimination, so this stage's artifacts can be kept as written.
- REVISE when a targeted reconstruction of this stage ({stage_name}) can fix the detected issues (for
  example: clarifying ambiguous public wording, restoring an omitted pre-research condition, correcting
  a formula/conclusion discrepancy in the solution, or tightening rubric discrimination between positive
  and negative submissions). State the exact files, IDs, and concrete modifications required.
- DISCARD when the check reveals a fundamental, unfixable scientific flaw in the source paper or task
  setup that cannot be remedied by reconstructing this stage. Identify the decisive evidence and explain
  why revision cannot salvage the task.

Write reason in Chinese and cite specific evidence files, IDs, or line ranges.
"""

DECIDE_FINAL_TASK = """
Make the final acceptance decision on the complete constructed PhysicsBench task in your workspace.
Inspect the entire TaskPath contents (sources/, problem/, solution/, grading/, and construct/) and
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
in sources/, and any artifacts or check reports already written under construct/, problem/, solution/,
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
