"""Four research stages with independent evidence and bounded feedback."""
import json
from pathlib import Path
from shutil import copytree

from ...store import read_json, sha, write_json
from ..base_constructor import BaseConstructor, UnsuitableResearch, report_rejection
from . import artifacts, grading, prompts
from .sessions import Declined, ask, copy, fields, require

WORKFLOW = "constructor_261224"
STAGES = ("source", "problem", "answer", "grading")
ARTIFACTS = ("research.json", "public.json", "derivation.json", "rubric.json")


def index_papers(sources, output):
    """Optional private reading aid. Never replace the actual source with extracted text."""
    try:
        from pypdf import PdfReader
        from pypdf.errors import PyPdfError
    except ImportError:
        return
    for path in [sources / "reference.pdf", *(sources / "supplements").glob("*.pdf")]:
        try:
            reader = PdfReader(path)
            pages = [f"[page {i}]\n{page.extract_text()}" for i, page in enumerate(reader.pages, 1)]
        except (PyPdfError, ValueError, KeyError, UnicodeError, NotImplementedError):
            continue
        output.mkdir(exist_ok=True)
        (output / (path.stem + ".txt")).write_text("\n\n".join(pages), encoding="utf-8")


class Constructor(BaseConstructor):
    def __init__(self, kind, *, max_revisions=3, output=Path("output") / WORKFLOW,
                 model="gpt-6.3-astra", reasoning_effort="medium", include_data=True,
                 supplements=True, **options):
        require(kind in prompts.DISCIPLINES, "Unknown discipline")
        require(type(max_revisions) is int and max_revisions >= 0, "Expected nonnegative revision limit")
        if options.pop("lean_project", None):
            raise ValueError("This workflow grades scientific reports and does not use Lean")
        self.kind = kind
        self.max_revisions = max_revisions
        super().__init__(output=output, model=model, reasoning_effort=reasoning_effort,
                         include_data=include_data, supplements=supplements, **options)

    @classmethod
    def get_parser(cls):
        parser = super().get_parser()
        parser.set_defaults(output=Path("output") / WORKFLOW, model="gpt-6.3-astra",
                            reasoning_effort="medium", include_data=True, supplements=True)
        parser.add_argument("--max-revisions", type=int, default=3)
        return parser

    @report_rejection
    def construct(self, research):
        with self.draft(research, self.kind, "construct") as (task, destination):
            index_papers(task / "sources", task / "construct/pages")
            build = Build(self, task)
            build.run()
            task.validate()
        return destination


class Build:
    """All per-paper state belongs to this draft. Only approved stages feed the next one."""

    def __init__(self, agent, task):
        self.agent, self.task = agent, task
        self.root = task / "construct"
        self.guide = f"\nDiscipline: {agent.kind}. " + prompts.DISCIPLINES[agent.kind]
        self.accepted = {}
        self.history = []
        self.banks = []

    def inputs(self):
        paths = {"sources": self.task / "sources"}
        if (self.root / "pages").is_dir():
            paths["pages"] = self.root / "pages"
        for name, folder in self.accepted.items():
            filename = ARTIFACTS[STAGES.index(name)]
            paths[filename] = folder / filename
            if name == "problem":
                paths["problem"] = folder / "problem"
            if name == "answer":
                paths["solution"] = folder / "solution"
        return paths

    def attempt(self, stage, directory, feedback, previous):
        inputs = self.inputs()
        evidence = directory / "evidence"
        evidence.mkdir(parents=True)
        if stage == "source":
            prompt = prompts.EXTRACT + prompts.SOURCE + self.guide
            prompt += '\nReturn {"question":"...", "finding":"...", "inputs":"...", "decision":"..."}'
            extraction = ask(self.agent, inputs, prompt, evidence / "independent.json")
            fields(extraction, "question", "finding", "inputs", "decision")

        filename = ARTIFACTS[STAGES.index(stage)]
        author_inputs = dict(inputs)
        directions = prompts.AUTHOR[stage] + self.guide + prompts.FORMAT[stage] + "\n" + self.agent.prompt
        if stage == "source":
            directions += prompts.SOURCE
        if feedback:
            directions += "\nRepair and recheck these defects without weakening the discovery:\n" + feedback
            if previous and (previous / filename).is_file():
                author_inputs["previous.json"] = previous / filename
        extras = {"problem": ("data",), "answer": ("replay.py",)}.get(stage, ())
        try:
            draft = ask(self.agent, author_inputs, directions, directory / filename, extras=extras)
        except Declined as exc:
            # A writer may mistake a repairable omission for an impossible task.
            allowed = (*STAGES[:STAGES.index(stage) + 1], "discard")
            msg = (f"Independently audit the {stage} author's rejection. Inspect the original evidence. "
                   f"Return the earliest stage that can repair the defect, one of {allowed}. "
                   "Choose discard only when preserving the discovery is impossible. "
                   'Return {"return_to":"...","evidence":"locator and reason","fix":"repair and retest"}.'
                   + self.guide + "\nProposed rejection: " + str(exc))
            reply = ask(self.agent, inputs, msg, directory / "rejection_review.json")
            fields(reply, "return_to", "evidence", "fix")
            require(reply["return_to"] in allowed, "Invalid rejection review")
            return reply["return_to"], [str(exc), reply["evidence"], reply["fix"]]
        inputs[filename] = directory / filename
        blockers = []
        if stage == "source":
            artifacts.graph(draft, self.agent.kind)
        elif stage == "problem":
            artifacts.problem(draft, read_json(inputs["research.json"]), directory, self.agent.kind)
            inputs["problem"] = directory / "problem"
            for i in range(1, 4):
                response = ask(self.agent, {"problem": inputs["problem"]}, prompts.READ,
                               evidence / f"reading_{i}.json")
                fields(response, *prompts.READING_FIELDS)
        elif stage == "answer":
            artifacts.answer(draft, self.requirements(), directory, self.agent.kind)
            inputs["solution"] = directory / "solution"
            try:
                blind = ask(self.agent, {"problem": inputs["problem"]}, prompts.SOLVE, evidence / "blind.json")
            except Declined as exc:
                blind = dict(complete=False, solution="No solution", checks=str(exc))
                write_json(evidence / "blind.json", blind)
            fields(blind, "solution", "checks")
            if blind.get("complete") is not True:
                blockers.append("Independent solution incomplete: " + blind["checks"])
        else:
            artifacts.rubric(draft, self.requirements())
            judge_inputs = {k: inputs[k] for k in ("problem", "solution", "rubric.json")}
            sources = {k: inputs[k] for k in ("sources", "pages") if k in inputs}
            blockers = grading.calibrate(self.agent, judge_inputs, sources, evidence, self.banks)
            inputs["blind.json"] = self.accepted["answer"] / "evidence/blind.json"

        return self.review(stage, directory, {**inputs, "evidence": evidence}, blockers)

    def requirements(self):
        return {r["id"] for r in read_json(self.accepted["problem"] / "problem/requirements.json")}

    def review(self, stage, directory, inputs, blockers):
        checks = dict(prompts.CHECKS[stage])
        graph = read_json(inputs["research.json"])
        for n, node in enumerate(graph["nodes"]):
            if node["kind"] == "decision" or node["id"] in graph["targets"]:
                checks[f"node_{n}"] = f"Verify fidelity, role, and no disclosure of {node['id']}."
        if stage == "answer" and self.agent.kind != "theoretical_physics":
            checks["replay"] = ("Inspect solution/replay.py. Verify that it uses only public inputs. "
                                "Compare its computed values against independent calculations and the paper. "
                                "Report the actual observed values and tolerances. Do not pass without evidence.")
        if stage in ("answer", "grading"):
            for key in sorted(self.requirements()):
                checks[key] = f"Trace {key} from targets through its public request and independent evidence."
        allowed = (*STAGES[:STAGES.index(stage) + 1], "discard")
        prompt = (prompts.REVIEW + self.guide + f"\nStage: {stage}. Allowed return_to: {allowed}. "
                  'Return one JSON object keyed exactly by the following check IDs, each value '
                  '{"passed":true,"evidence":"...","fix":"none","return_to":"' + stage + '"}.\n'
                  + json.dumps(checks) + "\nHost checks: " + json.dumps(blockers, ensure_ascii=False))
        audit = ask(self.agent, inputs, prompt, directory / "review.json")
        require(audit.keys() == checks.keys(), "Review did not cover the exact required checks")
        failures = {}
        for name, row in audit.items():
            fields(row, "evidence", "fix", "return_to")
            target = row["return_to"]
            require(type(row.get("passed")) is bool and target in allowed, "Invalid stage decision")
            if row["passed"]:
                require(target == stage, f"Contradictory approval for {name}")
            else:
                failures.setdefault(target, []).append(f"{name}: {row['evidence']} — {row['fix']}")
        if blockers:
            failures.setdefault(stage, []).extend(blockers)
        target = next((s for s in ("discard", *STAGES) if s in failures), None)
        return target, [issue for issues in failures.values() for issue in issues]

    def run(self):
        index = returns = 0
        previous, feedback = None, ""
        while index < len(STAGES):
            stage = STAGES[index]
            directory = self.root / "validation" / f"{len(self.history)+1:02d}-{stage}"
            try:
                target, issues = self.attempt(stage, directory, feedback, previous)
            except Declined as exc:
                target, issues = "discard", [str(exc)]
            except (ValueError, KeyError, TypeError) as exc:
                # Do not count malformed model output as a scientific rejection.
                if returns >= self.agent.max_revisions:
                    raise ValueError(f"Invalid {stage} artifact after revisions: {exc}") from exc
                target, issues = stage, [str(exc)]
            row = dict(stage=stage, passed=target is None, return_to=target, issues=issues,
                       directory=directory.relative_to(self.task).as_posix())
            write_json(directory / "decision.json", row)
            self.history.append(row)
            if target is None:
                self.accepted[stage] = directory
                previous, feedback = None, ""
                index += 1
                continue
            feedback = f"{stage}: " + "\n".join(issues)
            if target == "discard" or returns >= self.agent.max_revisions:
                reason = "rejected" if target == "discard" else "revision budget exhausted"
                raise UnsuitableResearch(f"{reason} at {feedback}")
            returns += 1
            previous = directory if target == stage else self.accepted[target]
            index = STAGES.index(target)
            for name in STAGES[index:]:
                self.accepted.pop(name, None)
            if "problem" not in self.accepted:
                self.banks.clear()
        self.publish()

    def publish(self):
        for stage, filename in zip(STAGES, ARTIFACTS, strict=True):
            dest = self.task / "grading" if stage == "grading" else self.root
            copy(self.accepted[stage] / filename, dest / filename)
        for stage, name in (("problem", "problem"), ("answer", "solution")):
            copytree(self.accepted[stage] / name, self.task / name, dirs_exist_ok=True)
        evidence = self.accepted["grading"] / "evidence"
        copy(evidence / "fresh/expectations.json", self.root / "scoring_cases.json")
        copy(Path(__file__).with_name("grade.py"), self.task / "grading/grade.py")
        write_json(self.root / "workflow.json", dict(
            workflow=WORKFLOW, kind=self.agent.kind, model=self.agent.model,
            reasoning_effort=self.agent.reasoning_effort, timeout=self.agent.timeout,
            max_revisions=self.agent.max_revisions, history=self.history,
            rubric_sha256=sha(self.task / "grading/rubric.json")))
