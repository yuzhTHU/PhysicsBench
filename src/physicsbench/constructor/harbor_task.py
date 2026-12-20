"""Framework-owned files for single-step theoretical physics tasks."""

import hashlib
import json
from pathlib import Path
from shutil import copyfile, rmtree

from ..store import read_json, write_file
from ..tasks import files_in

_CONFIG = """schema_version = "1.4"

[task]
name = "physicsbench/theory-{identity}"
description = "Theoretical physics rediscovery"

[environment]
network_mode = "no-network"

[agent]
timeout_sec = 3600

[verifier]
environment_mode = "separate"
timeout_sec = 1200

[verifier.environment]
network_mode = "public"

[verifier.env]
JUDGE_API_BASE = "${{JUDGE_API_BASE}}"
JUDGE_API_KEY = "${{JUDGE_API_KEY}}"
JUDGE_MODEL = "${{JUDGE_MODEL}}"
"""

_DOCKERFILE = """FROM python:3.12-slim
WORKDIR /workspace
COPY public/ /workspace/
"""


def environment(task: Path) -> None:
    metadata = read_json(task / "sources/metadata.json")
    key = json.dumps([metadata["id"], metadata.get("version")])
    identity = hashlib.sha256(key.encode()).hexdigest()[:16]
    write_file(task / "task/task.toml", _CONFIG.format(identity=identity))
    write_file(task / "task/environment/Dockerfile", _DOCKERFILE)


def _script(path: Path, command: str) -> None:
    write_file(path, "#!/bin/sh\nset -eu\n" + command + "\n")
    path.chmod(0o755)


def solution(task: Path) -> None:
    _script(task / "task/solution/solve.sh",
            "mkdir -p /logs/artifacts\ncp /solution/answer.md /logs/artifacts/submission.md")


def verifier(task: Path) -> None:
    tests = task / "task/tests"
    source = task / "task/solution"
    references = tests / "solution"
    files = files_in(source)
    if references.exists():
        rmtree(references)
    for path in files:
        if path.name == "solve.sh":
            continue
        target = references / path.relative_to(source)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.hardlink_to(path)
    copyfile(Path(__file__).with_name("rediscovery_grade.py"), tests / "grade.py")
    _script(tests / "test.sh", "exec python3 -I /tests/grade.py /logs/artifacts /workspace /logs/verifier")
