"""Grade a directory of Lean proof terms against the task's fixed propositions."""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ELABORATOR = """
open Lean Elab Term in
elab "physicsBenchTerm " s:str : term <= goal => do
  match Parser.runParserCategory (← getEnv) `term s.getString with
  | .error msg => throwError "{msg}"
  | .ok stx => elabTermEnsuringType stx goal
"""
AUDIT = """
run_cmd do
  for ax in (← Lean.collectAxioms `physicsbenchSubmission) do
    unless #[`propext, `Quot.sound, `Classical.choice].contains ax do
      throwError "unapproved axiom: {ax}"
"""


def lean_command(project: Path, grading: Path) -> list[str]:
    project = project.resolve()
    settings = json.loads((grading / "environment.json").read_text())
    if not (project / "lean-toolchain").is_file():
        raise ValueError("Set PHYSICS_BENCH_LEAN_PROJECT or --lean-project to a built PhysLean/Physlib checkout")
    if (project / "lean-toolchain").read_text().strip() != settings["toolchain"]:
        raise ValueError("Lean toolchain differs from grading/environment.json")
    if settings.get("revision"):
        rev = subprocess.check_output(["git", "-C", str(project), "rev-parse", "HEAD"], text=True).strip()
        if rev != settings["revision"]:
            raise ValueError("PhysLean revision differs from grading/environment.json")
    lake = shutil.which("lake") or str(Path(sys.prefix) / "bin/lake")
    env = dict(os.environ, PATH=str(Path(lake).parent) + os.pathsep + os.environ.get("PATH", ""))
    def lake_env(*args):
        return subprocess.check_output([lake, "env", *args], cwd=project, env=env, text=True, timeout=40).strip()
    prefix = Path(lake_env("lean", "--print-prefix")).resolve()
    command = ["bwrap", "--unshare-all", "--die-with-parent", "--clearenv", "--ro-bind", "/usr", "/usr",
               "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
               "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp", "--ro-bind", str(prefix), "/toolchain",
               "--setenv", "PATH", "/toolchain/bin:/usr/bin", "--setenv", "LANG", "C.UTF-8"]
    modules = []
    for entry in lake_env("printenv", "LEAN_PATH").split(os.pathsep):
        directory = (project / entry).resolve()
        if directory.is_dir() and directory != prefix / "lib/lean":
            mount = f"/modules/{len(modules)}"
            command.extend(["--ro-bind", str(directory), mount])
            modules.append(mount)
    return [*command, "--setenv", "LEAN_PATH", ":".join(modules)]


def compile_lean(command, source):
    with tempfile.TemporaryDirectory(prefix="physicsbench-lean-") as tmp:
        path = Path(tmp) / "Check.lean"
        path.write_text(source, encoding="utf-8")
        try:
            result = subprocess.run([*command, "--ro-bind", tmp, "/work", "--chdir", "/work", "--",
                                     "/toolchain/bin/lean", "-j1", "-M2048", "Check.lean"],
                                    capture_output=True, text=True, errors="replace", timeout=60)
        except subprocess.TimeoutExpired:
            return False, "Lean timed out"
        return result.returncode == 0, (result.stderr + result.stdout)[-950:].strip()


def grade(submission, project, grading):
    criteria = json.loads((grading / "rubric.json").read_text())["criteria"]
    command = lean_command(project, grading)
    context = "import Lean\n" + (grading / "Challenge.lean").read_text() + "\n" + ELABORATOR
    ready, detail = compile_lean(command, context + "\n".join(f"#check ({c['id']} : Prop)" for c in criteria))
    if not ready:
        raise ValueError("The trusted Lean challenge did not compile: " + detail)
    results = []
    for c in criteria:
        path = submission / (c["id"] + ".lean")
        ok, detail = False, "Missing proof term"
        if path.is_file() and not path.is_symlink():
            try:
                term = path.read_text(encoding="utf-8")
                # Lean parses this string as exactly one term in the trusted environment.
                expr = json.dumps(term, ensure_ascii=False)
                goal = f"\ntheorem physicsbenchSubmission : {c['id']} := physicsBenchTerm {expr}\n"
                ok, detail = compile_lean(command, context + goal + AUDIT)
            except UnicodeError:
                detail = "Expected UTF-8 Lean source"
        results.append({"id": c["id"], "score": c["points"] if ok else 0, "detail": detail})
    return {"score": sum(r["score"] for r in results), "max_score": 100, "criteria": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("submission", type=Path)
    parser.add_argument("--lean-project", type=Path, default=Path(os.getenv("PHYSICS_BENCH_LEAN_PROJECT", Path(sys.prefix) / "physlib")))
    args = parser.parse_args()
    try:
        print(json.dumps(grade(args.submission, args.lean_project, Path(__file__).resolve().parent), ensure_ascii=False))
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(2, f"Lean grading setup: {error}\n")
