"""Orchestrate isolated construction stages around an immutable public contract."""

import json
import subprocess
from pathlib import Path
from shutil import copyfile, copytree
from tempfile import TemporaryDirectory
from time import monotonic

from ..api.gateways import GatewayRoute
from ..core.codex_usage import read_codex_usage
from ..core.research import ResearchMetadata
from ..core.task_path import TaskPath
from ..runner import invoke
from ..store import read_json, sha, write_file, write_json
from ..tasks import files_in
from . import _rediscovery_prompts as prompts
from .author_checks import CHECK_COMMAND, CHECKED_ARTIFACTS, package_author_check
from .base_constructor import BaseConstructor, Rejection, UnsuitableResearch, install_grader, report_rejection
from .construction_plan import (CASES, DERIVATION, PUBLIC, RESEARCH, REQUIREMENTS, RUBRIC,
                                check_answer, check_cases, check_rubric, read_derivation, read_public, read_research,
                                render_public)
from .research_graph import ResearchGraph


def _copy(source: Path, target: Path) -> None:
    if source.is_dir():
        files_in(source)
        copytree(source, target, dirs_exist_ok=True)
    else:
        if not source.is_file() or source.is_symlink():
            raise ValueError(f"Expected a regular file: {source.name}")
        target.parent.mkdir(parents=True, exist_ok=True)
        copyfile(source, target)


def _index_pdf_pages(sources: Path) -> None:
    for pdf in (sources / "reference.pdf", *sorted((sources / "supplements").rglob("*.pdf"))):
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


class StagedConstructor(BaseConstructor):
    """Share isolation and public-contract handling across discipline-specific constructors."""

    discipline: str
    graph_type: type[ResearchGraph]
    judgment_kind: str
    research_guide: str
    public_guide = ""
    derivation_guide = ""
    answer_guide = ""
    numeric = False
    measured = False
    material_dir = "problem/materials"
    method = "scientific_rediscovery"
    grader = "rediscovery_grade.py"
    rubric_guide = 'Set method to "scientific_rediscovery".'
    extra_files: tuple[str, ...] = ()

    @classmethod
    def get_parser(cls):
        return super().get_parser()

    def _read_research(self, work: Path) -> ResearchGraph:
        graph = read_research(work, self.graph_type)
        if isinstance(graph, dict):
            raise UnsuitableResearch(f"{graph['reason']} ({graph['source_locator']})")
        return graph

    def _stage(self, task, route, activity, name, prompt, *, inputs, outputs, check,
               directions=""):
        """Run a new Codex agent with precisely the inputs needed for this stage."""
        prompt = prompts.COMMON + "\n" + prompt + directions
        prompt += (f"\nAfter writing {CHECKED_ARTIFACTS[name]}, run `cd /work && {CHECK_COMMAND}`. "
                   "It reports artifact-contract errors as JSON. Fix any it reports and recheck before finishing. "
                   "It checks the contract and does not certify scientific correctness. "
                   "Keep warranted scientific issues even when the artifact contract passes.\n")
        if name == "answer" and self.numeric:
            prompt += "The local check checks answer headings. The constructor will independently replay the reference program.\n"
        if self.prompt:
            prompt += "\nAdditional authoring directions, where compatible with this stage:\n" + self.prompt
        feedback = ""
        prior_drafts = {}
        for attempt in (1, 2):
            with TemporaryDirectory(prefix="pb-author-") as directory:
                logs = Path(directory)
                work = logs / "work"
                work.mkdir()
                for item in inputs:
                    _copy(task / item, work / item)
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
                                                   method=self.method))

                started = monotonic()
                result = invoke(work, logs, route, "codex", prompt + feedback, self.timeout, 40,
                                reasoning_effort=self.reasoning_effort, json_events=True, science=self.numeric,
                                author_check=checker, readonly=inputs)
                entry = dict(stage=name, attempt=attempt, seconds=round(monotonic() - started, 2), **result,
                             token_usage=read_codex_usage(logs / "stdout.log"))
                activity.append(entry)
                if result["status"] != "finished":
                    detail = result.get("error") or _failure(logs)
                    summary = f"Codex authoring {name} failed ({result['status']}, {entry['seconds']} s)"
                    raise RuntimeError(f"{summary}: {detail}" if detail else summary)
                try:
                    actual = set(files_in(work))
                    if any(not p.is_file() or sha(p) != digest for p, digest in provided.items()):
                        raise ValueError("Staged inputs were modified; write only to the requested outputs")
                    if any(p.is_relative_to(work / item) for p in actual - provided.keys() for item in inputs):
                        raise ValueError("Files were added to a staged input directory; inputs are read-only")
                    value = check(work)
                    for item in outputs:
                        _copy(work / item, task / item)
                    return value
                except (OSError, ValueError) as error:
                    entry["format_feedback"] = str(error)
                    if attempt == 2:
                        raise ValueError(f"Construction stage {name}: {error}") from error
                    feedback = "\nPrevious attempt did not match the artifact contract. Fix this: " + str(error)
                    for relative in outputs:
                        artifact = work / relative
                        if (artifact.is_file() and not artifact.is_symlink()
                                and artifact.resolve().is_relative_to(work) and artifact.stat().st_size <= 1_000_000):
                            prior_drafts[relative] = artifact.read_text(encoding="utf-8", errors="replace")
                    if prior_drafts:
                        feedback += "\nRead the previous output under previous_attempt/ and write the corrected file to the requested output path."

    def _answer(self, work: Path, plan: dict) -> None:
        check_answer(work, plan)

    def _public(self, work: Path, graph: ResearchGraph, sources: Path) -> dict:
        plan = read_public(work, graph, sources, self.measured)
        render_public(work, plan, self.material_dir, self.numeric, sources=sources)
        return plan

    def _rubric(self, work: Path, plan: dict) -> None:
        check_rubric(work, plan, self.method)

    @report_rejection
    def construct(self, research: ResearchMetadata) -> TaskPath | Rejection:
        route = GatewayRoute(self.provider, self.model)
        activity = []
        required = (RESEARCH, PUBLIC, REQUIREMENTS, DERIVATION, CASES, "construct/activity.json", *self.extra_files)
        with self.draft(research, self.discipline, "construct", required_files=required) as (task, destination):
            graph = self._stage(task, route, activity, "research", prompts.RESEARCH + self.research_guide,
                                inputs=("sources",), outputs=(RESEARCH,), check=self._read_research)
            write_json(task / RESEARCH, graph.to_dict())
            issues = []
            for _ in range(2):
                feedback = ""
                if issues:
                    feedback = ("\nThe previous derivation found specific public-contract defects. Recheck the cited "
                                "source and correct all defects in the affected public fields:\n"
                                + json.dumps(issues, ensure_ascii=False))
                public_prompt = prompts.PUBLIC + (prompts.MEASURED_PUBLIC if self.measured else "") + self.public_guide
                plan = self._stage(
                    task, route, activity, "public", public_prompt,
                    inputs=(RESEARCH, "sources"), outputs=(PUBLIC,), directions=feedback,
                    check=lambda work: self._public(work, graph, task / "sources"),
                )
                write_json(task / PUBLIC, plan)
                render_public(task, plan, self.material_dir, self.numeric)
                issues = self._stage(
                    task, route, activity, "derivation", prompts.DERIVATION + self.derivation_guide,
                    inputs=("problem", PUBLIC, RESEARCH, "sources"), outputs=(DERIVATION,),
                    check=lambda work: read_derivation(work, graph, plan, self.judgment_kind),
                )
                if not issues:
                    break
                activity[-1]["public_issues"] = issues
            if issues:
                details = "；".join(f"{item['public_id']} {item['source_locator']} {item['problem']}" for item in issues)
                raise ValueError(f"Unresolved public-contract defects: {details}")

            self._stage(task, route, activity, "answer", prompts.ANSWER + self.answer_guide,
                        inputs=("problem", DERIVATION), outputs=("solution",), check=lambda work: self._answer(work, plan))
            self._stage(task, route, activity, "cases", prompts.CASES, inputs=("problem", "solution"),
                        outputs=(CASES,), check=lambda work: check_cases(work, plan))
            self._stage(task, route, activity, "rubric", prompts.RUBRIC + self.rubric_guide,
                        inputs=("problem", "solution", CASES), outputs=(RUBRIC,),
                        check=lambda work: self._rubric(work, plan))
            requirements = {row["id"]: row for row in read_json(task / REQUIREMENTS)}
            rubric = read_json(task / RUBRIC)
            for criterion in rubric["criteria"]:
                criterion["deliverable"] = requirements[criterion["id"]]
            write_json(task / RUBRIC, rubric)
            install_grader(task, self.grader)
            write_json(task / "construct/activity.json", {"provider": route.provider, "model": route.model,
                                                          "reasoning_effort": self.reasoning_effort, "stages": activity})
        return destination
