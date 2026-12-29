"""Common output contract for independent research constructors.

Inputs are reviewed text artifacts, never paths to upload wholesale. Source
archives, notebooks, author sessions and original papers stay outside the task.
"""
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from typing import Mapping


@dataclass(frozen=True)
class ResearchEnvironment:
    instruction: str
    dockerfile: str
    public: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class ScientificVerifier:
    test_script: str
    private: Mapping[str, str] = field(default_factory=dict)
    oracle_script: str | None = None


def _write(root: Path, name: str, text: str) -> None:
    key = PurePosixPath(name)
    if (not key.parts or key.is_absolute() or '..' in key.parts or
            str(key) != name or '\\' in name or any(p.startswith('.') for p in key.parts)):
        raise ValueError(f'Unsafe package path {name!r}')
    if not isinstance(text, str) or not text.strip():
        raise ValueError(f'Empty file {name}')
    path = root / key
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf8') as f:
        f.write(text)
    if name.endswith('.sh'):
        path.chmod(0o755)


def construct_native(destination: Path, environment: ResearchEnvironment,
                     verifier: ScientificVerifier) -> Path:
    """Materialize a fresh Harbor 1.4 task. No LLM call or implicit publication.

    The agent delivers files in /logs/artifacts. The grader runs in a fresh
    copy of the image. Only supply trusted Dockerfiles and grading programs.
    """
    destination = Path(destination)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    destination.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=destination.parent) as tmp:
        task = Path(tmp) / 'task'
        _write(task, 'task.toml', '''schema_version = "1.4"

[agent]
timeout_sec = 1800.0

[environment]
network_mode = "no-network"
build_timeout_sec = 600.0

[verifier]
environment_mode = "separate"
timeout_sec = 300.0
''')
        _write(task, 'instruction.md', environment.instruction)
        _write(task, 'environment/Dockerfile', environment.dockerfile)
        for name, text in environment.public.items():
            _write(task / 'environment' / 'public', name, text)
        _write(task, 'tests/test.sh', verifier.test_script)
        for name, text in verifier.private.items():
            _write(task / 'tests', name, text)
        if verifier.oracle_script is not None:
            _write(task, 'solution/solve.sh', verifier.oracle_script)
        task.rename(destination)
    return destination
