"""Framework-owned files for single-step theoretical physics tasks."""

import hashlib
import json
from pathlib import Path
from shutil import copyfile

from ..store import read_json, write_file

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
    reference = tests / "solution/answer.md"
    reference.parent.mkdir(exist_ok=True)
    reference.unlink(missing_ok=True)
    reference.hardlink_to(task / "task/solution/answer.md")
    copyfile(Path(__file__).with_name("rediscovery_grade.py"), tests / "grade.py")
    _script(tests / "test.sh", "exec python3 -I /tests/grade.py /logs/artifacts /workspace /logs/verifier")
