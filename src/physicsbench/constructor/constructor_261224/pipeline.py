"""One coordinator per batch and fresh, role-specific blind threads."""
from collections import Counter
from contextlib import ExitStack, contextmanager
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import mkdtemp

from ...store import write_json
from ..base_constructor import BaseConstructor, UnsuitableResearch
from . import artifacts, grading, prompts
from .sessions import Session, fields, require

WORKFLOW = "constructor_261224"
STAGES = ("source", "problem", "answer", "grading")


def groups(ids, size):
    for start in range(0, len(ids), size):
        yield ids[start:start + size]


def solve_groups(ids):
    """Allow the last experimental group to take a theory overflow, as in the original run."""
    theory, computation, experiment = ([k for k in ids if k.startswith(p)] for p in prompts.KINDS)
    experiments = list(groups(experiment, 5))
    if experiments and len(theory) % 8 == 7:
        experiments[-1].append(theory.pop())
    yield from groups(theory, 8)
    yield from groups(computation, 6)
    yield from experiments


class Constructor(BaseConstructor):
    def __init__(self, kind, *, max_revisions=3, output=Path("output") / WORKFLOW,
                 model=prompts.HIGH, reasoning_effort="high", include_data=True,
                 supplements=True, evaluate=False, **options):
        require(kind in (*prompts.KINDS.values(), "mixed"), "Unknown discipline")
        require(type(max_revisions) is int and max_revisions >= 0, "Invalid revision limit")
        if options.pop("lean_project", None):
            raise ValueError("This workflow does not use Lean")
        self.kind, self.max_revisions, self.evaluate = kind, max_revisions, evaluate
        super().__init__(output=output, model=model, reasoning_effort=reasoning_effort,
                         include_data=include_data, supplements=supplements, **options)

    @classmethod
    def get_parser(cls):
        parser = super().get_parser()
        parser.set_defaults(output=Path("output") / WORKFLOW, model=prompts.HIGH,
                            reasoning_effort="high", include_data=True, supplements=True)
        parser.add_argument("--max-revisions", type=int, default=3)
        parser.add_argument("--evaluate", action="store_true")
        return parser

    def construct(self, research):
        return self.construct_many([research])[0]

    def construct_many(self, records):
        batch = Batch(self, list(records))
        self.last_run = batch.root
        return batch.run()


class Batch:
    def __init__(self, agent, records):
        self.agent = agent
        require(records, "Expected research metadata on the input stream")
        require(len({(r.id, r.version) for r in records}) == len(records), "Duplicate paper in batch")
        self.records, self.tasks, self.dest, self.rejected = {}, {}, {}, {}
        self.data, self.counts = {}, {"input": len(records)}
        self.by_domain = {}
        serial = Counter()
        for paper in records:
            if agent.kind == "mixed":
                require(len(paper.task_types) == 1 and paper.task_types[0] in prompts.LABELS,
                        f"{paper.id}: mixed input needs exactly one physics task_types label")
                prefix = prompts.LABELS[paper.task_types[0]]
            else:
                prefix = next(p for p, k in prompts.KINDS.items() if k == agent.kind)
            serial[prefix] += 1
            key = f"{prefix}{serial[prefix]:02d}"
            self.records[key] = paper
            self.data[key] = dict(history=[], revisions=0)
        runs = agent.output / "_runs"
        runs.mkdir(parents=True, exist_ok=True)
        self.root = Path(mkdtemp(dir=runs, prefix="batch-"))
        self.serial = 0
        self.by_domain["input"] = dict(serial)
        write_json(self.root / "papers.json", {k: [p.id, p.version] for k, p in self.records.items()})

    def active(self, prefix=""):
        return [k for p in prompts.KINDS for k in self.records
                if k[0] == p and k.startswith(prefix) and k not in self.rejected]

    @contextmanager
    def stage_paper(self, key):
        try:
            with self.agent.draft(self.records[key], prompts.KINDS[key[0]], "construct") as (task, dest):
                self.tasks[key], self.dest[key] = task, dest
                artifacts.index_papers(task / "sources", task / "construct/pages")
                yield
                if key in self.rejected:
                    raise UnsuitableResearch(self.rejected[key]["msg"])
        except UnsuitableResearch:
            if key not in self.rejected:
                raise

    def run(self):
        a = self.agent
        with ExitStack() as stack:
            self.lead = stack.enter_context(Session(a.model, a.reasoning_effort, a.timeout, persistent=True))
            # Keep the coordinator alive through optional scoring, after drafts are published.
            with ExitStack() as drafts:
                for key in self.records:
                    drafts.enter_context(self.stage_paper(key))
                for phase in STAGES:
                    if self.active():
                        getattr(self, phase)(self.active())
                    self.counts[phase] = len(self.active())
                    self.by_domain[phase] = {p: len(self.active(p)) for p in prompts.KINDS}
                    write_json(self.root / "summary.json", dict(counts=self.counts, rejected=self.rejected,
                               by_domain=self.by_domain, remaining=self.active(), grading_check="summary_only"))
                for k in self.active():
                    config = dict(workflow=WORKFLOW, kind=prompts.KINDS[k[0]], id=k, batch=self.root.name,
                                  model=a.model, reasoning_effort=a.reasoning_effort, timeout=a.timeout)
                    artifacts.publish(self.tasks[k], config, self.data[k])
            if a.evaluate and self.active():
                from .evaluation import evaluate
                evaluate(self)
        return [self.rejected.get(k, self.dest[k]) for k in self.records]

    def call(self, role, ids, prompt, *, model=None, inputs=None, context=None, session=None):
        """An explicit session continues the same thread. A model alone starts a blind child."""
        folder = self.root / role
        if session is not None:
            return session.ask(folder, prompt, ids, inputs, context)
        if model:
            with Session(model, "medium", self.agent.timeout) as child:
                return child.ask(folder, prompt, ids, inputs, context)
        return self.lead.ask(folder, prompt, ids, inputs, context)

    def turn(self, label):
        self.serial += 1
        return f"{self.serial:03d}-{label}"

    def sources(self, ids):
        files = {}
        for key in ids:
            files[key + "/sources"] = self.tasks[key] / "sources"
            pages = self.tasks[key] / "construct/pages"
            if pages.exists():
                files[key + "/pages"] = pages
        return files

    def public(self, ids):
        return {k: self.tasks[k] / "problem" for k in ids}

    def note(self, key, stage, row):
        fields(row, "evidence")
        self.data[key]["history"].append({"stage": stage, **row})

    def drop(self, key, stage, reason):
        self.rejected[key] = dict(ok=False, stage=stage, msg=reason, id=self.records[key].id)

    def retry(self, key, stage, reason):
        if self.data[key]["revisions"] >= self.agent.max_revisions:
            self.drop(key, stage, f"revision budget exhausted: {reason}")
            return False
        self.data[key]["revisions"] += 1
        return True

    def update(self, key, row):
        self.data[key]["statement"] = artifacts.problem(self.tasks[key], row)
        self.data[key].pop("answer", None)
        self.data[key].pop("rubric", None)

    def source(self, ids):
        sections = {p: [k for k in ids if k.startswith(p)] for p in prompts.KINDS}

        def screen(p):
            return self.call("screen-" + p, sections[p], prompts.SCREEN + prompts.DISCIPLINES[p],
                             model=prompts.HIGH, inputs=self.sources(sections[p]))

        with ThreadPoolExecutor(max_workers=3) as pool:
            screening = {p: pool.submit(screen, p) for p, keys in sections.items() if keys}
        for p, future in screening.items():
            keys, guide, reviews = sections[p], prompts.DISCIPLINES[p], future.result()
            for row in reviews.values():
                fields(row, "evidence", "task")
                require(row["decision"] in ("keep", "check", "drop"), "Invalid screen decision")
            # A single controller, with the prior domains in context. Bound output per turn.
            for group in groups(keys, 12):
                drafts = self.call(self.turn("draft"), group, prompts.DRAFT + guide + "\n" + self.agent.prompt,
                                   context={k: reviews[k] for k in group}, inputs=self.sources(group))
                for k in group:
                    row = drafts[k]
                    self.note(k, "source", row)
                    if row["action"] == "drop":
                        self.drop(k, "source", row["evidence"])
                    else:
                        require(row["action"] == "keep", "Invalid source action")
                        self.update(k, row)

    def read(self, ids, readers):
        label = self.turn("read")

        def review(model):
            return self.call(f"{label}-{model}", ids, prompts.READ, model=model, inputs=self.public(ids))

        with ThreadPoolExecutor(max_workers=len(readers)) as pool:
            reviews = list(pool.map(review, readers))
        for rows in reviews:
            for row in rows.values():
                fields(row, "reading", "evidence")
                require(type(row["ok"]) is bool, "Missing reading verdict")
        revised = []
        for group in groups(ids, 12):
            context = {k: dict(statement=self.data[k]["statement"], readings=[r[k] for r in reviews])
                       for k in group}
            edits = self.call(self.turn("edit"), group, prompts.EDIT, context=context)
            for k in group:
                row = edits[k]
                self.note(k, "problem", row)
                action = row["action"]
                if action == "drop":
                    self.drop(k, "problem", row["evidence"])
                elif action == "revise":
                    if self.retry(k, "problem", row["evidence"]):
                        self.update(k, row)
                        revised.append(k)
                else:
                    require(action == "keep", "Invalid edit action")
        return revised

    def recheck(self, ids):
        while ids:
            ids = self.read(ids, (prompts.ASTRA,))

    def problem(self, ids):
        if theory := [k for k in ids if k.startswith("T")]:
            self.read(theory, prompts.READERS)
        if remaining := self.active():
            revised = self.read(remaining, (prompts.ASTRA, prompts.HIGH, prompts.SOL))
            self.recheck(revised)

    def answer(self, ids):
        pending = ids
        while pending:
            revised, again = [], []
            for group in solve_groups(pending):
                public = self.public(group)
                # Do not expose the blind work to the coordinator before it commits its own results.
                with ThreadPoolExecutor(max_workers=1) as pool:
                    solve = pool.submit(self.call, self.turn("solve"), group, prompts.SOLVE,
                                        inputs=public, model=prompts.HIGH)
                    reference = self.call(self.turn("reference"), group, prompts.REFERENCE, inputs=public)
                    blind = solve.result()
                for k in group:
                    fields(reference[k], "answer", "checks")
                    fields(blind[k], "solution", "checks")
                    require(type(blind[k]["complete"]) is bool, "Missing blind completion flag")
                context = {k: dict(statement=self.data[k]["statement"], reference=reference[k],
                                   blind=blind[k]) for k in group}
                if experiments := [k for k in group if k.startswith("E")]:
                    audit = self.call(self.turn("experiment"), experiments, prompts.EXPERIMENT,
                                      inputs=self.sources(experiments), model=prompts.HIGH,
                                      context={k: context[k] for k in experiments})
                    for k in experiments:
                        fields(audit[k], "evidence")
                        require(type(audit[k]["ok"]) is bool, "Missing experimental verdict")
                        context[k]["experiment"] = audit[k]
                rows = self.call(self.turn("adjudicate"), group, prompts.ADJUDICATE, context=context)
                for k in group:
                    row = rows[k]
                    self.note(k, "answer", row)
                    action = row["action"]
                    if action == "drop":
                        self.drop(k, "answer", row["evidence"])
                    elif action == "keep" and blind[k]["complete"]:
                        fields(row, "answer")
                        self.data[k]["answer"] = row["answer"]
                    else:
                        require(action in ("keep", "retry", "revise"), "Invalid answer decision")
                        if self.retry(k, "answer", row["evidence"]):
                            if action == "revise":
                                self.update(k, row)
                                revised.append(k)
                            again.append(k)
            self.recheck(revised)
            pending = [k for k in again if k not in self.rejected]

    def grading(self, ids):
        pending = ids
        while pending:
            for group in groups(pending, 13):
                context = {k: {f: self.data[k][f] for f in ("statement", "answer", "feedback")
                               if f in self.data[k]} for k in group}
                rows = self.call(self.turn("rubric"), group, prompts.RUBRIC, context=context)
                for k in group:
                    artifacts.rubric(rows[k])
                    self.data[k]["rubric"] = rows[k]
            context = {k: {f: self.data[k][f] for f in ("statement", "answer", "rubric")} for k in pending}
            audit = self.call(self.turn("audit"), pending, prompts.AUDIT, context=context, model=prompts.ASTRA)
            bank, expected = {}, {}
            for k in pending:
                descriptions, expected[k] = grading.cases(self.data[k]["rubric"], ids.index(k))
                bank[k] = dict(statement=self.data[k]["statement"], cases=descriptions)
            results = self.call(self.turn("cases"), pending, prompts.CASES, context=bank, model=prompts.HIGH)
            again = []
            for k in pending:
                fields(audit[k], "evidence")
                fields(results[k], "evidence")
                require(type(audit[k]["ok"]) is bool, "Invalid grading audit")
                codes = results[k]["codes"]
                require(isinstance(codes, list) and len(codes) == 5, "Expected five summary scores")
                for code in codes:
                    grading.score(code)
                record = dict(evidence=audit[k]["evidence"], audit=audit[k], cases=bank[k]["cases"],
                              expected=expected[k], observed=results[k])
                self.note(k, "grading", record)
                if not audit[k]["ok"] or codes != expected[k]:
                    if self.retry(k, "grading", f"summary check failed: {record}"):
                        self.data[k]["feedback"] = record
                        again.append(k)
            pending = again
