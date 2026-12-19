"""Directory format shared by physics discovery tasks."""
import json
import re
from pathlib import Path

from .public_materials import check_input_size, check_public_materials


class TaskPath(type(Path())):
    """A concrete pathlib path to a self-contained benchmark task."""
    required = (
        "sources/metadata.json", "sources/reference.pdf",
        "problem/statement.md", "problem/submission_spec.md",
        "solution/answer.md", "grading/rubric.json", "grading/grade.py",
    )

    harbor_required = (
        "sources/metadata.json", "sources/reference.pdf", "task/task.toml", "task/instruction.md",
        "task/environment/Dockerfile", "task/environment/public/instruction.md",
        "task/environment/public/requirements.json",
        "task/solution/answer.md", "task/solution/solve.sh", "task/tests/rubric.json",
        "task/tests/grade.py", "task/tests/test.sh", "task/tests/solution/answer.md",
    )

    @property
    def harbor(self) -> bool:
        return (self / "task").is_dir()

    def artifact(self, name: str) -> Path:
        """Resolve logical stage names without exposing private files to public-only stages."""
        if self.harbor:
            first, _, rest = name.partition("/")
            roots = {"problem": "task/environment/public", "solution": "task/solution", "grading": "task/tests"}
            if first in roots:
                return self / roots[first] / rest
        return self / name

    def scaffold(self, *extra_dirs: str, harbor: bool = False) -> None:
        self.mkdir()
        for name in (self.harbor_required if harbor else self.required):
            path = self / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        for name in extra_dirs:
            (self / name).mkdir(parents=True, exist_ok=True)

    def _require_files(self, names) -> None:
        for name in names:
            path = self / name
            if not path.is_file() or path.stat().st_size == 0:
                raise ValueError(f"Missing or empty task file: {name}")
            if path.suffix != ".pdf" and not path.read_text(encoding="utf-8").strip():
                raise ValueError(f"Empty task file: {name}")

    def check_layout(self, *extra_files: str) -> list[dict]:
        """Check packaging. A filename containing {id} is required for every rubric item."""
        from ..tasks import files_in
        files = files_in(self)
        problem = self.artifact("problem")
        check_input_size(p for p in files if p.is_relative_to(problem))
        self._require_files(self.harbor_required if self.harbor else self.required)
        if self.harbor:
            for original, copy in (("instruction.md", "environment/public/instruction.md"),
                                   ("solution/answer.md", "tests/solution/answer.md")):
                if (self / "task" / original).read_bytes() != (self / "task" / copy).read_bytes():
                    raise ValueError(f"Stale Harbor copy: {copy}")
            for script in ("solution/solve.sh", "tests/test.sh"):
                if not (self / "task" / script).stat().st_mode & 0o111:
                    raise ValueError(f"Not executable: {script}")
        with (self / "sources/reference.pdf").open("rb") as stream:
            if b"%PDF-" not in stream.read(1024):
                raise ValueError("sources/reference.pdf is not a PDF")
        criteria = json.loads(self.artifact("grading/rubric.json").read_text())["criteria"]
        if not isinstance(criteria, list) or not criteria:
            raise ValueError("rubric.criteria must be a nonempty list")
        seen = set()
        for item in criteria:
            key = item["id"]
            if (not re.fullmatch("[a-z][a-z0-9_]*", key) or key in seen
                    or type(item["points"]) is not int or item["points"] <= 0
                    or not isinstance(item["description"], str) or not item["description"].strip()):
                raise ValueError(f"Invalid rubric criterion: {item}")
            seen.add(key)
        if sum(c["points"] for c in criteria) != 100:
            raise ValueError("rubric points must sum to 100")
        for name in extra_files:
            if "{id}" in name:
                self._require_files(name.format(id=c["id"]) for c in criteria)
            else:
                self._require_files([self.artifact(name).relative_to(self)])
        return criteria

    def validate(self) -> list[dict]:
        """Explicit diagnostic for callers checking an existing task's public references."""
        criteria = self.check_layout()
        check_public_materials(self.artifact("problem"))
        return criteria
