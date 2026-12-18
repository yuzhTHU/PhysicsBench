"""Blind, offline agent workspaces with a host-side inference-only transport."""
import hashlib
import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import sysconfig
import tempfile
import time
import uuid
from pathlib import Path

from .model import parse_answer
from .relay import codex_route_args, relay
from .store import PKG, ROOT, RUNS, now, read_json, sha, write_json
from .tasks import files_in, grade, validate

LOCAL = "http://127.0.0.1:18761"
HARNESSES = ("codex", "cc", "dsh")


def binary(name):
    path = shutil.which(name)
    if not path and name == "dsh":
        local = ROOT / "venv/harnesses/dsh/node_modules/.bin/dsh"
        if local.is_file():
            path = local
    if not path:
        raise ValueError(f"Executable {name!r} not found on PATH")
    return Path(path).resolve()


def harness_version(harness):
    try:
        if harness == "dsh":
            exe = binary("dsh")
            package = next(p / "package.json" for p in exe.parents if (p / "package.json").is_file()
                           and read_json(p / "package.json").get("name") == "@deepseek-ai/dsh")
            return read_json(package)["version"]
        exe = binary("claude" if harness == "cc" else "codex")
        return subprocess.check_output([exe, "--version"], timeout=8, text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, ValueError, StopIteration, subprocess.SubprocessError):
        return None


def offline_workspace(work):
    """Mount one work directory and the system runtime, with no host network or home."""
    return [str(binary("bwrap")), "--unshare-all", "--die-with-parent", "--new-session", "--clearenv",
           "--ro-bind", "/usr", "/usr", "--tmpfs", "/usr/local", "--symlink", "usr/bin", "/bin",
           "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
           "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp", "--tmpfs", "/home",
           "--bind", str(work), "/work", "--chdir", "/work"]


def science_bindings():
    """Expose the pinned Python and numerical libraries without mounting the project or venv."""
    stdlib = Path(sysconfig.get_path("stdlib")).resolve()
    target = "/runtime/lib/" + stdlib.name
    packages = target + "/site-packages"
    flags = ["--ro-bind", str(Path(sys.executable).resolve()), "/runtime/bin/python3",
             "--symlink", "python3", "/runtime/bin/python",
             "--ro-bind", str(stdlib), target, "--tmpfs", packages]
    libpython = Path(sysconfig.get_config_var("LIBDIR") or "/usr/lib") / (sysconfig.get_config_var("LDLIBRARY") or "")
    if libpython.is_file():
        library = libpython.resolve()
        flags += ["--ro-bind", str(library), "/runtime/lib/" + library.name]
        if library.name != libpython.name:
            flags += ["--symlink", library.name, "/runtime/lib/" + libpython.name]
    for name in ("numpy", "scipy"):
        spec = importlib.util.find_spec(name)
        if spec is None or spec.origin is None:
            raise ValueError(f"Install {name} in the PhysicsBench Python environment")
        source = Path(spec.origin).resolve().parent
        flags += ["--ro-bind", str(source), packages + "/" + name]
        libraries = source.with_name(name + ".libs")
        if libraries.is_dir():
            flags += ["--ro-bind", str(libraries), packages + "/" + libraries.name]
    return flags


def command(harness, model, work, socket_path, *,
            reasoning_effort=None, last_message=None, lean_runtime=None, json_events=False, science=False,
            author_check=None, readonly=()):
    cmd = offline_workspace(work) + ["--ro-bind", str(socket_path), "/route.sock",
                                    "--ro-bind", str(PKG / "worker.py"), "/worker.py"]
    for source in readonly:
        cmd += ["--ro-bind", str(work / source), f"/work/{source}"]
    if author_check is not None:
        cmd += ["--ro-bind", str(author_check), "/runtime/check-artifact.pyz"]
    env = dict(PATH="/runtime:/usr/bin:/bin", HOME="/home/agent", LANG="C.UTF-8", USER="agent", TMPDIR="/tmp")
    if science:
        cmd += science_bindings()
        env.update(PATH="/runtime/bin:" + env["PATH"], OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
    if lean_runtime is not None:
        toolchain, libraries = lean_runtime
        cmd += ["--ro-bind", str(toolchain), "/lean"]
        env["PATH"] = "/lean/bin:" + env["PATH"]
        mounts = []
        for index, library in enumerate(libraries):
            mount = f"/lean-modules/{index}"
            mounts.append(mount)
            cmd += ["--ro-bind", str(library), mount]
        env["LEAN_PATH"] = ":".join(mounts)
    if harness == "codex":
        exe = binary("codex")
        cmd += ["--ro-bind", str(exe), "/runtime/codex"]
        for helper in ("codex-exec-server", "codex-code-mode-host"):
            if (exe.parent / helper).is_file():
                cmd += ["--ro-bind", str(exe.parent / helper), "/runtime/" + helper]
        env["BENCH_TOKEN"] = "local"
        inside = ["codex", "exec", "--ignore-user-config", "--skip-git-repo-check", "--ephemeral",
                  *codex_route_args(LOCAL + "/v1"), "-c", 'web_search="disabled"',
                  "-c", 'approval_policy="never"', "--disable", "apps", "--disable", "browser_use",
                  "--sandbox", "danger-full-access", "-m", model]
        if reasoning_effort is not None:
            inside += ["-c", "model_reasoning_effort=" + json.dumps(reasoning_effort)]
        if last_message is not None:
            inside += ["--output-last-message", "/work/" + last_message]
        if json_events:
            inside += ["--json"]
        inside += ["-"]
        # The outer OS namespace supplies containment, including for CLI shell tools.
    elif harness == "cc":
        exe = binary("claude")
        cmd += ["--ro-bind", str(exe), "/runtime/claude"]
        env.update(ANTHROPIC_BASE_URL=LOCAL, ANTHROPIC_API_KEY="local", CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1")
        inside = ["claude", "-p", "--bare", "--no-session-persistence", "--strict-mcp-config",
                  "--disable-slash-commands", "--tools", "Read,Write,Edit,Bash,Glob,Grep",
                  "--permission-mode", "dontAsk", "--allowedTools", "Read,Write,Edit,Bash,Glob,Grep", "--model", model]
    else:
        exe = binary("dsh")
        modules = next((p for p in exe.parents if p.name == "node_modules"), None)
        if not modules:
            raise ValueError("Use the npm @deepseek-ai/dsh launcher")
        bundled_node = modules / ".bin/node"
        node = bundled_node.resolve() if bundled_node.is_file() else binary("node")
        cmd += ["--ro-bind", str(modules), "/opt/node_modules", "--ro-bind", str(node), "/runtime/node"]
        overlay = work.parent / "dsh.json"
        write_json(overlay, [
            {"id": "agent-default-model", "config": {"provider": "bench", "model": model}},
            {"id": "llm-pi-ai", "config": {"providers": {"bench": {
                "displayName": "Benchmark provider", "apiKeyEnv": "BENCH_TOKEN",
                "api": "openai-completions", "baseURL": LOCAL + "/v1",
                "models": [{"id": model, "name": model, "contextWindow": 128000}]
            }}}},
            {"id": "session-title-llm", "disabled": True}
        ])
        cmd += ["--ro-bind", str(overlay), "/dsh-patch.yml"]
        env.update(BENCH_TOKEN="local", DSH_HOME="/home/agent/.dsh")
        inside = ["node", "/opt/node_modules/" + exe.relative_to(modules).as_posix(), "--profile", "headless",
                  "--patch", "/dsh-patch.yml", "--permission-mode", "workspace-write", "--approval-policy", "never", "-"]
    for key, val in env.items():
        cmd += ["--setenv", key, val]
    return cmd + ["--", "/usr/bin/python3", "/worker.py", *inside]


def invoke(work, logs, provider, harness, prompt, timeout, calls, *,
           reasoning_effort=None, last_message=None, lean_runtime=None, json_events=False, science=False,
           author_check=None, readonly=()):
    """Run one CLI. Only work is mutable and visible to the agent."""
    result = {"status": "error", "timed_out": False}
    with relay(work.parent / "route.sock", provider, calls) as route:
        try:
            cmd = command(harness, provider.model, work, work.parent / "route.sock",
                          reasoning_effort=reasoning_effort, last_message=last_message,
                          lean_runtime=lean_runtime, json_events=json_events, science=science,
                          author_check=author_check, readonly=readonly)
            with (logs / "stdout.log").open("wb") as out, (logs / "stderr.log").open("wb") as err:
                proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=out, stderr=err, start_new_session=True)
                try:
                    proc.communicate(prompt.encode(), timeout=timeout)
                except (subprocess.TimeoutExpired, KeyboardInterrupt) as error:
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    proc.wait()
                    if isinstance(error, KeyboardInterrupt):
                        raise
                    result.update(status="timeout", timed_out=True)
                result["exit_code"] = proc.returncode
                if proc.returncode == 0:
                    result["status"] = "finished"
        except (OSError, ValueError) as exc:
            result["error"] = str(exc)
        result["calls"] = route.calls
        result["call_limit_reached"] = route.exhausted
        if route.exhausted and result["status"] == "error":
            result["status"] = "call_limit"
    return result


def capture_submission(work, logs, record):
    path = work / "submission.json"
    if record["status"] != "finished" and not (record["status"] in {"timeout", "call_limit"} and path.is_file()):
        return
    try:
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError("Submission must be a regular file")
        result = read_json(path) if path.exists() else parse_answer((logs / "stdout.log").read_text())
        if not isinstance(result, dict):
            raise ValueError("Expected a JSON object")
        write_json(logs / "submission.json", result)
        record["status"] = "submitted"
    except (OSError, ValueError) as exc:
        record["error"] = str(exc)
        if record["status"] not in {"timeout", "call_limit"}:
            record["status"] = "invalid_submission"


def run(task, harness, provider, timeout, calls):
    meta, _ = validate(task)
    if timeout < 1 or calls < 1:
        raise ValueError("Budgets must be positive")
    parent = RUNS / task.name
    parent.mkdir(parents=True, exist_ok=True)
    run_id = "run_" + uuid.uuid4().hex[:12]
    dest = parent / run_id
    started = time.monotonic()
    record = dict(id=run_id, task=task.name, title=meta["title"], visibility=meta["visibility"],
                  harness=harness, harness_version=harness_version(harness), model=provider.model,
                  api_base=provider.base, started=now(),
                  timeout=timeout, max_calls=calls, status="error")
    with tempfile.TemporaryDirectory(dir=parent) as staging, tempfile.TemporaryDirectory(prefix="pb-") as tmp:
        stage = Path(staging) / run_id
        stage.mkdir()
        root = Path(tmp)
        work = root / "work"
        shutil.copyfile(task / "task.json", stage / "task.json")
        for part in ("problem", "answer"):
            shutil.copytree(task / part, stage / part, symlinks=True)
        meta, _ = validate(stage)
        record.update(title=meta["title"], visibility=meta["visibility"])
        paths = [stage / "task.json", *files_in(stage / "problem"), *files_in(stage / "answer")]
        manifest = {str(p.relative_to(stage)): sha(p) for p in paths}
        record["task_version"] = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
        write_json(stage / "manifest.json", manifest)
        shutil.copytree(stage / "problem", work)
        (stage / "answer").rename(stage / "reference")
        prompt = (work / "problem.md").read_text() + "\n\nWork in /work. Write submission.json here, or return that JSON as your final message."
        record.update(invoke(work, stage, provider, harness, prompt, timeout, calls))
        capture_submission(work, stage, record)
        # Keep regular solver files for audit without following solver-created links.
        outputs = stage / "workspace"
        outputs.mkdir()
        for folder, _, names in os.walk(work, followlinks=False):
            for name in names:
                p = Path(folder) / name
                if not p.is_symlink() and p.is_file():
                    copy = outputs / p.relative_to(work)
                    copy.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(p, copy)
        record["seconds"] = round(time.monotonic() - started, 2)
        record["finished"] = now()
        write_json(stage / "run.json", record)
        if record["status"] == "submitted":
            grade(stage)
        stage.rename(dest)
    return dest, record
