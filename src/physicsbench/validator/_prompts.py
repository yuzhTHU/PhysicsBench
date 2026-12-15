"""Role-specific instructions and structured Codex outputs."""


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

EXTRACT_TASK = """
Read problem/ and solution/answer.md. Extract what the task asks and what the reference answer
establishes. Identify which details are in the public task, which are in the reference answer only,
and which are presented as adaptations or assumptions. Name the origin of important inputs as the
task states it. Read public assets and submission requirements when relevant.
""" + _EXTRACTION

_CITATIONS = """
In the review, justify each conclusion with specific evidence locations. For each risk, return area,
a short risk label (omit the words 质量风险), a detailed explanation, and actual line ranges in the
listed evidence files. Use nl -ba to get the line numbers. Cite only material you read, use paths
exactly as listed or staged, and include at least one evidence range per finding. Return an empty
findings array when no risk is identified. Do not invent a finding to fill the array.
"""

REVIEW_SOURCE = """
Compare source.md and task.md item by item. Cover these five questions in your Markdown review:
1. Does the problem correspond to a real scientific question addressed by the paper?
2. Do its data, conditions and assumptions come from the source or constitute reasonable,
   explicitly described adaptations?
3. Are the scientific conclusions in the answer supported by the paper?
4. Were any important applicability conditions omitted?
5. Was the scientific meaning changed or were the results generalized beyond the evidence?
Pair specific supporting or contradicting statements from the two documents. Include the original
paper page/equation or task section reported in the extraction, including when you find no risk.
Identify any check the extracts leave unresolved. The evidence files for findings are source.md
and task.md.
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
Read problem/, solution/answer.md and reading_1.md through reading_3.md. The three reports
are independent interpretations of the public task, written before any attempt to solve it.
Identify the intended requirements evidenced by the reference answer, then compare each
report against both the public wording and that intent. In the Markdown review cover:

1. Material ambiguities. Name each plausible interpretation, the public wording that
   permits it, which readers adopted or noticed it, and how the choice changes a scientific
   conclusion, method constraint, deliverable or evaluation of a valid submission.
2. Requirements any reader missed or misread. Identify the requirement, the affected reader
   reports and what each understood. Distinguish a public requirement the reader overlooked
   from one the public task expresses only implicitly or inaccurately.
3. Expectations found in the answer that the public task does not communicate. If a reading
   fits the public wording but conflicts with the answer, check for a missing condition,
   convention or deliverable. Cite the answer requirement and the relevant public wording
   or omission. A step used by one reference solution or an undisclosed target value is
   not itself a hidden requirement. Consider whether another scientifically valid approach
   should be accepted under the public task.

State which categories have no material issue. Agreement between the readers does not by
itself settle whether their reading matches the intended task. Distinguish actionable issues
from harmless wording differences. For each material issue, name a precise clarification or
a change to the answer expectation. The evidence files are the three reading Markdown files,
the textual files in problem/ and solution/answer.md.
""" + _CITATIONS

GENERATE_CASES = """
Use only sources/ and problem/ to solve the task and prepare independent grading test submissions.
Read problem/submission_spec.md and every public input needed to prepare the submissions. Create
actual submission files under submissions/<case-id>/, one distinct, nonempty directory per case.
Use lowercase alphanumeric IDs with hyphens or underscores. Use the exact submission format so the
cases probe scientific correctness, except where a partial answer necessarily omits a deliverable.

Build three or more cases: a scientifically correct answer, a partial answer with authentic correct
work and a clear omission or mistake, and a plausible but scientifically wrong answer. When practical
use an independently derived or equivalent correct solution. Base your classification on scientific
reasoning and public submission requirements. Explain exactly what makes each case qualify and how
any correct numerical values or proof terms were derived. Submit files rather than placeholders.
Do not look for the hidden answer, rubric, or grader. Do not write executable tests against the grader.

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
answers scored too low, wrong answers scored too high, inconsistent handling of partial credit,
and failures to rank scientifically better submissions higher. Examine failed replays separately:
distinguish a missing runtime or inadequate test case from a defect in the grader. Explain which
constraints remain unevaluated, even if no defect is established. Do not assume that every violated
expectation is the grader's fault. Discuss weaknesses of the test expectations or local runtime
in the review. Report a grading finding only when evidence points to a risk in the grader, rubric,
or reference answer.

For findings cite the relevant scores/<case-id>.json, expectations.json, checks.json, submission
files or grading/ files. Cite which case or rubric item and, where demonstrated, the observed and
expected scores.
""" + _CITATIONS

DECIDE_TASK = """
Make the final decision on this candidate physics benchmark task. Read the supplied validation
evidence JSON. Each evidence_dir is a directory relative to your workspace. Read each scope's
review.md, findings.json and the specific supporting files before reaching a decision. In
particular, examine the source and task extracts for scientific fidelity and the observed grading
checks, submissions, and individual scores for grading correctness. Examine the independent
problem readings and the clarity review for ambiguity, missed requirements and undisclosed
reference-answer expectations. Consider their effect on a scientifically valid submission.

Return exactly one of these decisions.
- ACCEPT when the available evidence supports publishing the task as written. Explain why the
  scientific claim and its applicability were preserved, the public requirements are clear,
  and the grading evidence is adequate.
- REVISE when a targeted change can address a substantive issue or when an essential verification
  is inconclusive. Name the affected task files or rubric criteria and give the concrete change
  or check needed before reconsidering the task.
- DISCARD when the core scientific question or conclusion is unsupported or is unsuited to an
  independent benchmark task, and fixing it would require replacing the intended research result
  or fundamentally rebuilding the task. Identify the decisive evidence and explain why a targeted
  revision would be insufficient.

State the reason in Chinese and cite specific evidence files relative to the run directory,
with a line range, criterion ID, case ID, or section as appropriate. Distinguish observed failures
from a test author's expectation, a missing runtime, or an unresolved comparison. An empty
findings list alone does not establish that a scope was fully checked. The decision is advisory.
"""
