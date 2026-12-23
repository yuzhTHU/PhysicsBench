"""Shared isolated authoring stages and review-revision helpers for task constructors."""

import json
import subprocess
from pathlib import Path
from shutil import copyfile, copytree, rmtree
from tempfile import TemporaryDirectory
from time import monotonic

from ..api.gateways import GatewayRoute
from ..core.codex_usage import read_codex_usage
from ..core.task_path import TaskPath
from ..runner import invoke
from ..store import read_json, sha, write_file, write_json
from ..tasks import files_in
from . import _rediscovery_prompts as prompts
from . import harbor_task
from ._review import (CHECKS_FILE, ValidationEvidence, read_rebuttals, read_stage_checks,
                      record_stage_checks)
from .author_checks import CHECK_COMMAND, CHECKED_ARTIFACTS, package_author_check
from .base_constructor import BaseConstructor, TaskRejection, UnsuitableResearch, install_grader
from .construction_plan import (CASES, DERIVATION, PUBLIC, REQUIREMENTS, RESEARCH, RUBRIC,
                                check_answer, check_cases, check_rubric, check_theory_brief, read_derivation,
                                read_public, read_research, render_public)
from .research_graph import ResearchGraph


def _copy(source: Path, target: Path, *, clean_dir: bool = False) -> None:
    if source.is_dir():
        files_in(source)
        if clean_dir and target.exists():
            rmtree(target)
        copytree(source, target, dirs_exist_ok=True)
    else:
        if not source.is_file() or source.is_symlink():
            raise ValueError(f"Expected a regular file: {source.name}")
        target.parent.mkdir(parents=True, exist_ok=True)
        copyfile(source, target)


def _index_pdf_pages(sources: Path) -> None:
    supplements = sorted((sources / "supplements").rglob("*.pdf")) if (sources / "supplements").is_dir() else []
    for pdf in (sources / "reference.pdf", *supplements):
        if not pdf.is_file():
            continue
        try:
            result = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], check=True, capture_output=True,
                                    encoding="utf-8", errors="replace", timeout=30)
        except (OSError, subprocess.SubprocessError):
            continue
        pages = [f"[PDF page {number}]\n{page.strip()}"
                 for number, page in enumerate(result.stdout.replace("\x00", "").split("\f"), 1) if page.strip()]
        if pages:
            write_file(pdf.with_name(pdf.stem + "-pages.txt"), "\n\n".join(pages) + "\n")


def _failure(logs: Path) -> str:
    for line in reversed((logs / "stdout.log").read_text(encoding="utf-8", errors="replace").splitlines()):
        if not line.startswith("{"):
            continue
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "turn.failed":
            return str(event.get("error", {}).get("message", ""))[-800:]
        if event.get("type") == "error":
            return str(event.get("message", ""))[-800:]
    return (logs / "stderr.log").read_text(encoding="utf-8", errors="replace")[-800:].strip()


def _existing_drafts(task: TaskPath, paths: tuple[str, ...]) -> dict[str, str]:
    drafts: dict[str, str] = {}
    for relative in paths:
        artifact = task.artifact(relative)
        if artifact.is_file() and not artifact.is_symlink() and 0 < artifact.stat().st_size <= 1_000_000:
            drafts[relative] = artifact.read_text(encoding="utf-8", errors="replace")
    return drafts


def _revision_feedback(stage_label: str, evidence: list[ValidationEvidence],
                       reason: str, rebuttal: str = "") -> str:
    all_findings = [finding for item in evidence for finding in item.findings]
    blocking = [f for f in all_findings if not f.startswith("[minor]")]
    payload = {"decision_reason": reason, "blocking_findings": blocking or all_findings}
    if rebuttal:
        payload["overruled_rejection_note"] = rebuttal
    return (
        f"\nRevise the {stage_label} artifacts to resolve ONLY the blocking issues identified during verification, "
        "without over-specifying minor choices or disclosing the paper's private solution path. "
        "Inspect previous_attempt/ when present and write the updated artifacts to the requested output paths:\n"
        + json.dumps(payload, ensure_ascii=False, indent=2)
    )


class StagedConstructor(BaseConstructor):
    """Share isolated stage execution and contract validation across constructors."""

    discipline: str
    graph_type: type[ResearchGraph]
    judgment_kind: str
    research_guide: str
    public_guide = ""
    public_specifics = prompts.PUBLIC_SPECIFICS
    derivation_guide = ""
    answer_guide = ""
    numeric = False
    measured = False
    material_dir = "problem/materials"
    method = "scientific_rediscovery"
    grader = "rediscovery_grade.py"
    rubric_guide = 'Set method to "scientific_rediscovery".'
    extra_files: tuple[str, ...] = ()

    reference_program: str | None = None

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
            check_fn=lambda attempt_dir: self.reviewer.check_problem(task, attempt_dir),
        )

    def build_solution(self, task: TaskPath) -> TaskPath:
        """Determine derivation route, build solution/, check conclusion consistency, and review/revise."""
        val_root = task / "construct/validation/solution"
        drafts = (DERIVATION, "solution/answer.md")
        if self.reference_program:
            drafts += (f"solution/{self.reference_program}",)
        return self._verify_and_optionally_revise(
            task,
            stage_key="solution",
            step_name="build_solution",
            val_root=val_root,
            task_artifacts=("problem", "solution", DERIVATION),
            draft_paths=drafts,
            author_fn=lambda directions="", seed_drafts=None: self._author_solution(
                task, directions=directions, seed_drafts=seed_drafts,
            ),
            check_fn=lambda attempt_dir: [
                self.reviewer.check_solution_consistency(task, attempt_dir / "solution_consistency")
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
                self.reviewer.check_grading_correctness(task, attempt_dir / "grading_correctness")
            ],
        )

    @property
    def required_files(self) -> tuple[str, ...]:
        return (RESEARCH, PUBLIC, REQUIREMENTS, DERIVATION, CASES,
                "construct/activity.json", CHECKS_FILE, *self.extra_files)

    def _route(self) -> GatewayRoute:
        return GatewayRoute(self.provider, self.model)

    def _append_activity(self, task: TaskPath, route: GatewayRoute, entry: dict) -> None:
        path = task / "construct/activity.json"
        if path.is_file() and path.stat().st_size > 0:
            existing = read_json(path)
            stages = list(existing.get("stages", []))
        else:
            stages = []
        stages.append(entry)
        write_json(path, {
            "provider": route.provider,
            "model": route.model,
            "reasoning_effort": self.reasoning_effort,
            "stages": stages,
        })

    def _read_research(self, work: Path) -> ResearchGraph:
        graph = read_research(work, self.graph_type)
        if isinstance(graph, dict):
            raise UnsuitableResearch(f"{graph['reason']} ({graph['source_locator']})")
        return graph

    def _load_graph(self, task: TaskPath) -> ResearchGraph:
        return self._read_research(task)

    def _stage(self, task: TaskPath, route: GatewayRoute | None, activity: list | None,
               name: str, prompt: str, *, inputs: tuple[str, ...], outputs: tuple[str, ...],
               check, directions: str = "", seed_drafts: dict[str, str] | None = None):
        """Run a fresh Codex agent with strictly the staged inputs needed for this stage."""
        if route is None:
            route = self._route()
        prompt = prompts.COMMON + "\n" + prompt + directions
        prompt += (f"\nAfter writing {CHECKED_ARTIFACTS[name]}, run `cd /work && {CHECK_COMMAND}`. "
                   "It reports artifact-contract errors as JSON. Fix any it reports and recheck before finishing. "
                   "It checks the contract and does not certify scientific correctness. "
                   "Keep warranted scientific issues even when the artifact contract passes.\n")
        if name == "answer" and self.numeric:
            prompt += "The local checker verifies headings and program syntax. Test the program against problem/ before finishing. The host will independently replay it.\n"
        if self.prompt:
            prompt += "\nAdditional authoring directions, where compatible with this stage:\n" + self.prompt
        feedback = ""
        prior_drafts = dict(seed_drafts or {})
        for attempt in (1, 2):
            with TemporaryDirectory(prefix="pb-author-") as directory:
                logs = Path(directory)
                work = logs / "work"
                work.mkdir()
                for item in inputs:
                    _copy(task.artifact(item), work / item)
                if "sources" in inputs:
                    _index_pdf_pages(work / "sources")
                    packaged_data = [p.relative_to(work / "sources").as_posix()
                                     for p in files_in(work / "sources")
                                     if p.is_relative_to(work / "sources/data")]
                    write_json(work / "sources/data-inventory.json", packaged_data)
                for relative, draft in prior_drafts.items():
                    write_file(work / "previous_attempt" / relative, draft)
                provided = {p: sha(p) for p in files_in(work)}
                for name_out in outputs:
                    (work / name_out).parent.mkdir(parents=True, exist_ok=True)
                checker = logs / "check-artifact.pyz"
                package_author_check(checker, dict(stage=name, graph_type=self.graph_type.__name__,
                                                   judgment_kind=self.judgment_kind, measured=self.measured,
                                                   material_dir=self.material_dir, numeric=self.numeric,
                                                   method=self.method, harbor=self.harbor, reference_program=self.reference_program))

                started = monotonic()
                result = invoke(work, logs, route, "codex", prompt + feedback, self.timeout, 40,
                                reasoning_effort=self.reasoning_effort, json_events=True, science=self.numeric,
                                author_check=checker, readonly=inputs)
                entry = dict(stage=name, attempt=attempt, seconds=round(monotonic() - started, 2), **result,
                             token_usage=read_codex_usage(logs / "stdout.log"))
                if activity is not None:
                    activity.append(entry)
                if result["status"] != "finished":
                    detail = result.get("error") or _failure(logs)
                    summary = f"Codex authoring {name} failed ({result['status']}, {entry['seconds']} s)"
                    raise RuntimeError(f"{summary}: {detail}" if detail else summary)
                if (task / "construct").is_dir():
                    self._append_activity(task, route, entry)
                try:
                    actual = set(files_in(work))
                    if any(not p.is_file() or sha(p) != digest for p, digest in provided.items()):
                        raise ValueError("Staged inputs were modified; write only to the requested outputs")
                    if any(p.is_relative_to(work / item) for p in actual - provided.keys() for item in inputs):
                        raise ValueError("Files were added to a staged input directory; inputs are read-only")
                    value = check(work)
                    for item in outputs:
                        _copy(work / item, task.artifact(item), clean_dir=True)
                    return value
                except (OSError, ValueError) as error:
                    entry["format_feedback"] = str(error)
                    if (task / "construct").is_dir():
                        # Update stored activity entry with format_feedback
                        doc = read_json(task / "construct/activity.json")
                        doc["stages"][-1] = entry
                        write_json(task / "construct/activity.json", doc)
                    if attempt == 2:
                        raise ValueError(f"Construction stage {name}: {error}") from error
                    feedback = "\nPrevious attempt did not match the artifact contract. Fix this: " + str(error)
                    if isinstance(error, FileNotFoundError):
                        feedback += (
                            f"\nWrite {CHECKED_ARTIFACTS[name]} under /work in this session, even when "
                            "reporting an allowed rejection. A final message alone is not an artifact."
                        )
                    for relative in outputs:
                        artifact = work / relative
                        if (artifact.is_file() and not artifact.is_symlink()
                                and artifact.resolve().is_relative_to(work) and artifact.stat().st_size <= 1_000_000):
                            prior_drafts[relative] = artifact.read_text(encoding="utf-8", errors="replace")
                    if prior_drafts:
                        feedback += "\nRead the previous output under previous_attempt/ and write the corrected file to the requested output path."

    def _answer(self, work: Path, plan: dict) -> None:
        check_answer(work, plan, self.reference_program)

    def _public(self, work: Path, graph: ResearchGraph, sources: Path) -> dict:
        plan = read_public(work, graph, sources, self.measured, numeric=self.numeric)
        if "unsuitable" in plan:
            raise TaskRejection(f"{plan['reason']} ({plan['source_locator']})")
        if self.judgment_kind == "research_judgment":
            check_theory_brief(plan)
        render_public(work, plan, self.material_dir, self.numeric, sources=sources, harbor=self.harbor)
        return plan

    def _rubric(self, work: Path, plan: dict) -> None:
        check_rubric(work, plan, self.method)

    def _author_dag(self, task: TaskPath) -> ResearchGraph:
        rebuttals = read_rebuttals(task, "build_dag")
        directions = ""
        if rebuttals:
            latest = rebuttals[-1]
            directions = (
                "\nA previous rejection of this paper was overruled by the audit reviewer. "
                f"Previous rejection: {latest['rejection']}\n"
                f"Audit reviewer rebuttal: {latest['rebuttal']}\n"
                "Construct the complete in-scope research dependency DAG in construct/research.json."
            )
        route = self._route()
        graph = self._stage(task, route, None, "research", prompts.RESEARCH + self.research_guide,
                            inputs=("sources",), outputs=(RESEARCH,), directions=directions,
                            check=self._read_research)
        write_json(task / RESEARCH, graph.to_dict())
        return graph

    def _prepare_public(self, task: TaskPath, plan: dict, graph: ResearchGraph) -> dict:
        return plan

    def _author_problem(self, task: TaskPath, *, directions: str = "",
                        seed_drafts: dict[str, str] | None = None) -> dict:
        route = self._route()
        graph = self._load_graph(task)
        public_prompt = prompts.PUBLIC + self.public_specifics
        public_prompt += (prompts.MEASURED_PUBLIC if self.measured else "") + self.public_guide
        if self.numeric:
            public_prompt += prompts.NUMERIC_PUBLIC
        plan = self._stage(
            task, route, None, "public", public_prompt,
            inputs=(RESEARCH, "sources"), outputs=(PUBLIC,),
            directions=directions, seed_drafts=seed_drafts,
            check=lambda work: self._public(work, graph, task / "sources"),
        )
        plan = self._prepare_public(task, plan, graph)
        write_json(task / PUBLIC, plan)
        render_public(task, plan, self.material_dir, self.numeric, harbor=self.harbor)
        if self.harbor:
            harbor_task.environment(task)
        return plan

    def _author_solution(self, task: TaskPath, *, directions: str = "",
                         seed_drafts: dict[str, str] | None = None) -> None:
        route = self._route()
        graph = self._load_graph(task)
        plan = read_json(task / PUBLIC)
        outcome = self._stage(
            task, route, None, "derivation", prompts.DERIVATION + self.derivation_guide,
            inputs=("problem", PUBLIC, RESEARCH, "sources"), outputs=(DERIVATION,),
            directions=directions,
            seed_drafts={k: v for k, v in (seed_drafts or {}).items() if k == DERIVATION},
            check=lambda work: read_derivation(work, graph, plan, self.judgment_kind),
        )
        if isinstance(outcome, dict) and "unsuitable" in outcome:
            raise TaskRejection(f"{outcome['reason']} ({outcome['source_locator']})")
        if isinstance(outcome, list) and outcome:
            details = "；".join(
                f"{item['public_id']} ({item['source_locator']}): {item['problem']}" for item in outcome
            )
            raise TaskRejection(f"求解路径缺少必要证据或公开输入存在阻碍性缺陷：{details}")

        self._stage(
            task, route, None, "answer", prompts.ANSWER + self.answer_guide,
            inputs=("problem", DERIVATION), outputs=("solution",),
            directions=directions,
            seed_drafts={k: v for k, v in (seed_drafts or {}).items() if k != DERIVATION},
            check=lambda work: self._answer(work, plan),
        )

        if self.harbor:
            harbor_task.solution(task)

    def _author_grading(self, task: TaskPath, *, directions: str = "",
                        seed_drafts: dict[str, str] | None = None) -> None:
        route = self._route()
        plan = read_json(task / PUBLIC)
        cases_prompt = prompts.CASES + (prompts.NUMERIC_CASES if self.numeric else "")
        self._stage(
            task, route, None, "cases", cases_prompt,
            inputs=("problem", "solution"), outputs=(CASES,),
            directions=directions,
            seed_drafts={k: v for k, v in (seed_drafts or {}).items() if k == CASES},
            check=lambda work: check_cases(work, plan),
        )
        self._stage(
            task, route, None, "rubric", prompts.RUBRIC + self.rubric_guide,
            inputs=("problem", "solution", CASES), outputs=(RUBRIC,),
            directions=directions,
            seed_drafts={k: v for k, v in (seed_drafts or {}).items() if k == RUBRIC},
            check=lambda work: self._rubric(work, plan),
        )
        requirements = {row["id"]: row for row in read_json(task.artifact(REQUIREMENTS))}
        rubric = read_json(task.artifact(RUBRIC))
        for criterion in rubric["criteria"]:
            criterion["deliverable"] = requirements[criterion.get("requirement_id", criterion["id"])]
        write_json(task.artifact(RUBRIC), rubric)
        if self.harbor:
            harbor_task.verifier(task)
        else:
            install_grader(task, self.grader)

    def _load_saved_evidence(self, task: TaskPath, stage_key: str) -> list[ValidationEvidence]:
        saved = read_stage_checks(task).get(stage_key, {})
        items = []
        for row in saved.get("initial_checks", ()):
            rel = row["evidence_dir"]
            items.append(ValidationEvidence(row["scope"], list(row["findings"]), task / rel))
        return items

    def _verify_and_optionally_revise(
        self,
        task: TaskPath,
        *,
        stage_key: str,
        step_name: str,
        val_root: Path,
        task_artifacts: tuple[str, ...],
        draft_paths: tuple[str, ...],
        author_fn,
        check_fn,
    ) -> TaskPath:
        def check_revision():
            evidence = check_fn(val_root / "attempt_2")
            if self.judgment_kind == "research_judgment" and stage_key == "problem" and any(
                not f.startswith("[minor]") for item in evidence for f in item.findings
            ):
                # Give the author one last repair before freezing the public contract.
                feedback = _revision_feedback(stage_key, evidence, "Resolve remaining public contract defects.")
                author_fn(directions=feedback, seed_drafts=_existing_drafts(task, draft_paths))
                evidence = check_fn(val_root / "attempt_3")
            return evidence

        prior = read_stage_checks(task).get(stage_key)
        rebuttals = read_rebuttals(task, step_name)
        if isinstance(prior, dict) and prior.get("decision") == "DISCARD" and rebuttals:
            initial_evidence = self._load_saved_evidence(task, stage_key)
            latest_rebuttal = rebuttals[-1]["rebuttal"]
            reason = prior.get("decision_reason", "")
            feedback = _revision_feedback(stage_key, initial_evidence, reason, latest_rebuttal)
            author_fn(directions=feedback, seed_drafts=_existing_drafts(task, draft_paths))
            post_evidence = check_revision()
            record_stage_checks(
                task, stage_key,
                initial_evidence=initial_evidence,
                decision="OVERRULED_DISCARD",
                decision_reason=f"{reason}（审核驳回放弃决定：{latest_rebuttal}）",
                revised=True,
                post_revision_evidence=post_evidence,
            )
            return task

        extra_directions = ""
        if rebuttals:
            latest = rebuttals[-1]
            extra_directions = (
                "\nA previous rejection in this stage was overruled by the audit reviewer. "
                f"Previous rejection: {latest['rejection']}\n"
                f"Audit reviewer rebuttal: {latest['rebuttal']}\n"
                "Proceed to complete the stage artifacts accurately from the available materials."
            )
        author_fn(directions=extra_directions)
        attempt_1 = val_root / "attempt_1"
        initial_evidence = check_fn(attempt_1)
        verdict = self.reviewer.decide_stage(
            task, step_name, initial_evidence, attempt_1, task_artifacts=task_artifacts,
        )
        decision, reason = verdict["decision"], verdict["reason"]
        if decision == "DISCARD":
            record_stage_checks(
                task, stage_key,
                initial_evidence=initial_evidence,
                decision="DISCARD",
                decision_reason=reason,
                revised=False,
            )
            raise TaskRejection(reason)
        if decision == "REVISE":
            feedback = _revision_feedback(stage_key, initial_evidence, reason)
            author_fn(directions=feedback, seed_drafts=_existing_drafts(task, draft_paths))
            post_evidence = check_revision()
            record_stage_checks(
                task, stage_key,
                initial_evidence=initial_evidence,
                decision="REVISE",
                decision_reason=reason,
                revised=True,
                post_revision_evidence=post_evidence,
            )
            return task

        record_stage_checks(
            task, stage_key,
            initial_evidence=initial_evidence,
            decision="ACCEPT",
            decision_reason=reason,
            revised=False,
        )
        return task
