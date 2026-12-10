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
CERTIFICATE_LIMIT = 32 * 1024 * 1024
KERNEL_RECEIPT = "PHYSICSBENCH_KERNEL_VERIFIED"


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


def compile_lean(command, source, *, certificate=None, writable=False, receipt=None):
    with tempfile.TemporaryDirectory(prefix="physicsbench-lean-") as tmp:
        path = Path(tmp) / "Check.lean"
        path.write_text(source, encoding="utf-8")
        mounts = [] if certificate is None else ["--bind" if writable else "--ro-bind", str(certificate), "/proof.json"]
        args = [*command, *mounts, "--ro-bind", tmp, "/work", "--chdir", "/work", "--",
                "/usr/bin/prlimit", f"--fsize={CERTIFICATE_LIMIT}", "--",
                "/toolchain/bin/lean", "-j1", "-M2048", "Check.lean"]
        with tempfile.TemporaryFile() as log:
            try:
                result = subprocess.run(args, stdout=log, stderr=subprocess.STDOUT, timeout=120)
            except subprocess.TimeoutExpired:
                return False, "Lean timed out"
            log.seek(max(0, log.tell() - 8192))
            lines = log.read().decode(errors="replace").splitlines()
        if result.returncode or (receipt is not None and receipt not in lines):
            return False, "\n".join(lines)[-950:] or "Lean verification did not complete"
        return True, ""


def verify_term(command, context, criterion, term, certificate_source):
    """Elaborate the term, then kernel-check data alone in a fresh trusted environment."""
    trusted = context + "\n" + certificate_source + "\n"
    submitted = json.dumps(term, ensure_ascii=False)
    producer = (trusted + ELABORATOR + f"\ntheorem physicsbenchSubmission : {criterion} := physicsBenchTerm {submitted}\n"
                + "run_cmd PhysicsBenchCertificate.save `physicsbenchSubmission\n")
    verifier = trusted + f"run_cmd PhysicsBenchCertificate.check `{criterion}\n"
    with tempfile.TemporaryDirectory(prefix="physicsbench-proof-") as tmp:
        certificate = Path(tmp) / "proof.json"
        certificate.touch()
        ready, detail = compile_lean(command, producer, certificate=certificate, writable=True)
        if not ready:
            return False, detail
        if not 0 < certificate.stat().st_size <= CERTIFICATE_LIMIT:
            return False, "Missing or oversized proof certificate"
        return compile_lean(command, verifier, certificate=certificate, receipt=KERNEL_RECEIPT)


def grade(submission, project, grading):
    criteria = json.loads((grading / "rubric.json").read_text())["criteria"]
    command = lean_command(project, grading)
    context = "import Lean\n" + (grading / "Challenge.lean").read_text() + "\n"
    certificate_source = (grading / "proof_certificate.lean").read_text()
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
                ok, detail = verify_term(command, context, c["id"], term, certificate_source)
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
