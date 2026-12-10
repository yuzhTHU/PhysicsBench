"""Hand off scientific authorship to a harness using a Markdown brief."""
import shutil
import subprocess
import tempfile
import time
import uuid
from pathlib import Path
from urllib.parse import quote

from .runner import invoke
from .collector.utils import get
from .store import DATA, PKG, TASKS, read_json, sha, slug, write_json, write_file
from .tasks import files_in, new_task, validate


def materialize(record, evidence, folder):
    folder.mkdir()
    manifest = []
    if evidence:
        for index, file in enumerate(evidence, 1):
            if not file.is_file():
                raise ValueError(f"Missing supporting material: {file}")
            target = folder / f"{index}-{file.name}"
            shutil.copyfile(file, target)
            manifest.append(dict(file=target.name, sha256=sha(target)))
    elif record["source"] == "manual":
        target = folder / record["document"]
        shutil.copyfile(DATA / "documents" / target.name, target)
        manifest.append(dict(file=target.name, sha256=sha(target)))
    else:
        if record["source"] == "arxiv":
            urls = [("paper.pdf", "https://arxiv.org/pdf/" + quote(record["version"], safe="/."))]
        elif record["source"] == "lefttosolve":
            key = quote(record["problem_id"], safe="")
            urls = [("proof.lean", "https://raw.githubusercontent.com/lefttosolve2/open-math-agents/main/proofs/" + key + ".lean")]
        else:
            prefix = "https://github.com/Okidoki9903/unsolved-science/blob/"
            if not record["url"].startswith(prefix):
                raise ValueError("Unknown submission URL. Pass --evidence with the primary material.")
            url = record["url"].replace(prefix, "https://raw.githubusercontent.com/Okidoki9903/unsolved-science/", 1)
            urls = [("submission.json", url)]
            if record.get("proof_url", "").startswith(prefix):
                urls.append(("proof.lean", record["proof_url"].replace(prefix, "https://raw.githubusercontent.com/Okidoki9903/unsolved-science/", 1)))
        for name, url in urls:
            target = folder / name
            target.write_bytes(get(url))
            manifest.append(dict(file=name, url=url, sha256=sha(target)))
    for doc in list(folder.iterdir()):
        if doc.suffix.lower() == ".pdf":
            if not shutil.which("pdftotext"):
                raise ValueError("pdftotext is required for PDF evidence")
            subprocess.run(["pdftotext", "-layout", str(doc), str(doc) + ".txt"], check=True, timeout=90)
    return manifest


def structured_draft(task, evidence, instructions, provider, timeout, calls):
    """For small text-based results, hand one object to the deterministic packager."""
    texts = {}
    for file in sorted(evidence.iterdir()):
        if file.suffix.lower() in {".md", ".txt", ".lean", ".json", ".csv"}:
            if file.stat().st_size > 200_000:
                raise ValueError("Large supporting file: use a file-capable author harness")
            texts[file.name] = file.read_text(encoding="utf-8")
    if not texts or sum(map(len, texts.values())) > 65000:
        raise ValueError("Use the file-capable harness for large or binary-only evidence")
    meta = read_json(task / "task.json")
    material = {"source": read_json(task / "editorial/source.json"), "evidence": texts}
    instructions += (
        "\n本次用 JSON 对象交付，宿主脚本代写文件。返回 title、domain（例如 D6）、method、scope、"
        "problem_md、answer_md、reference（标准提交对象）、rubric（含 objective 和 subjective 数组）。"
        "如确需向解题者提供数据，input_files 列出证据目录中可公开给解题者的 CSV 文件名，其他情况用空数组。"
        "题面给出精确输入与待测判断；只说明 JSON 字段和类型，禁止给出已填值的输出示例。"
        "用中文写题面、模范回答和评分说明。目标是有限规模、几秒内可重算的定量结果。"
        "将目标写成涉及全部比较组的可检验命题；需要独立复算比较两侧，不能只算一侧或预设结论。"
        "如果无法从材料得到可靠参照，只返回 missing 字段。"
    )
    deadline = time.monotonic() + timeout
    for attempt in range(min(calls, 2)):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ValueError("Structured author exceeded its wall-clock budget")
        proposal = provider.chat_json(instructions, material, timeout=remaining)
        if proposal.get("missing"):
            raise ValueError("Author needs more material: " + str(proposal["missing"]))
        try:
            for k in ("title", "domain", "method", "scope", "problem_md", "answer_md"):
                if not isinstance(proposal.get(k), str) or not proposal[k].strip():
                    raise ValueError("Missing text field: " + k)
            chosen = proposal.get("input_files", [])
            if not isinstance(chosen, list) or any(n not in texts or not n.endswith(".csv") for n in chosen):
                raise ValueError("input_files must be a list of supplied CSV names")
            for previous in (task / "problem").glob("*.csv"):
                previous.unlink()
            for n in chosen:
                shutil.copyfile(evidence / n, task / "problem" / n)
            write_file(task / "problem/problem.md", proposal["problem_md"])
            write_file(task / "answer/answer.md", proposal["answer_md"])
            write_json(task / "answer/reference.json", proposal["reference"])
            write_json(task / "answer/rubric.json", proposal["rubric"])
            write_json(task / "task.json", dict(meta, **{k:proposal[k] for k in ("title","domain","method","scope")},
                                               stage="generated"))
            validate(task, render=True)
            return {"status":"finished", "calls":attempt + 1, "timed_out":False}
        except (KeyError, ValueError, TypeError) as err:
            if attempt + 1 == min(calls, 2):
                raise
            material["validation_error"] = str(err)
            material["previous_proposal"] = proposal


def author(record, name, provider, harness, timeout, calls, evidence):
    dest = TASKS / slug(name)
    if dest.exists():
        raise ValueError(f"Task already exists: {name}")
    if timeout < 1 or calls < 1:
        raise ValueError("Budgets must be positive")
    logs = DATA / "author-jobs" / uuid.uuid4().hex
    logs.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="pb-author-") as tmp:
        work = Path(tmp) / "work"
        work.mkdir()
        manifest = materialize(record, evidence, work / "evidence")
        new_task(record, name, work)
        checker = work / "check/physicsbench"
        checker.mkdir(parents=True)
        for module in ("__init__.py", "tasks.py", "store.py"):
            shutil.copyfile(PKG / module, checker / module)
        write_file(work / "check/validate.py",
                   "from pathlib import Path\nfrom physicsbench.tasks import validate\n"
                   + f"validate(Path('/work/{name}'), render=True)\nprint('OK')\n")
        prompt = (PKG / "guides/author.md").read_text() + (
            f"\n\n当前评测工作区为 /work。请实际生成 /work/{name} 下的 problem、answer、task.json。"
            "主要证据已下载到 /work/evidence/，请直接读取，按其真实范围出题。"
            "对于理论题可将源命题中能够独立重现的定量特例做成试制题，在 scope 说明所限范围。"
            "题面和模范回答用中文。客观字段须由题面明确指定。"
            "参考 JSON 的 report 应自含推导。若证据不足，写 /work/missing.md 说明缺口。"
            "完成前务必用 python3 /work/check/validate.py 运行宿主校验器的副本，并修复报错直到输出 OK。"
            "不要修改 check/。task.json 保留 domain 字段，它的值是单个字符串 D1 至 D9。"
            "所有客观输出只用顶层字段，field 必须等于 reference.json 的一个键。choice 的 expected 必须是字符串。"
            "题面隐去来源标识。检查参考解与评分标准是否逐项一致。"
        )
        if harness == "chat":
            try:
                result = structured_draft(work / name, work / "evidence", (PKG / "guides/author.md").read_text(),
                                          provider, timeout, calls)
            except (OSError, ValueError, KeyError, TypeError) as err:
                shutil.copytree(work / name, logs / "draft")
                write_json(logs / "author.json", dict(source_id=record["id"], model=provider.model, status="error", error=str(err)))
                raise ValueError(f"{err}. Author files: {logs}") from err
        else:
            result = invoke(work, logs, provider, harness, prompt, timeout, calls)
        job = dict(source_id=record["id"], harness=harness, model=provider.model, **result)
        job["harness_status"] = result["status"]
        if result["status"] == "finished":
            job["status"] = "validating"
        write_json(logs / "author.json", job)
        generated = work / name
        files_in(generated)
        if result["status"] != "finished":
            partial = logs / "draft"
            for part in ("problem", "answer"):
                if (generated / part).is_dir():
                    shutil.copytree(generated / part, partial / part)
            if (generated / "task.json").is_file():
                shutil.copyfile(generated / "task.json", partial / "task.json")
            raise ValueError(f"Author {result['status']}; partial files and logs: {logs}")
        missing = work / "missing.md"
        if missing.is_file() and not missing.is_symlink():
            shutil.copyfile(missing, logs / "missing.md")
            write_json(logs / "author.json", dict(job, status="missing_evidence"))
            raise ValueError(f"Insufficient evidence. See {logs / 'missing.md'}")
        meta = read_json(generated / "task.json")
        meta.update(source_id=record["id"], source_url=record["url"], source_date=record["date"],
                    visibility=record["visibility"], stage="generated")
        TASKS.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=TASKS) as tmp_out:
            ready = Path(tmp_out) / name
            ready.mkdir()
            for part in ("problem", "answer"):
                shutil.copytree(generated / part, ready / part)
            write_json(ready / "task.json", meta)
            write_json(ready / "editorial/source.json", record)
            write_json(ready / "editorial/evidence.json", dict(files=manifest, harness=harness, model=provider.model))
            if record["visibility"] == "private":
                (ready / ".gitignore").write_text("*\n")
            try:
                validate(ready, render=True)
            except (OSError, ValueError, TypeError, KeyError) as error:
                shutil.copytree(ready, logs / "draft")
                write_json(logs / "author.json", dict(job, status="invalid_package", error=str(error)))
                raise ValueError(f"Generated package failed validation: {error}. Recoverable draft: {logs / 'draft'}") from error
            ready.rename(dest)
            write_json(logs / "author.json", dict(job, status="generated", task=name))
    return dest
