"""Controlled execution of untrusted code: Docker containers and the Harbor CLI.

Nothing generated (patches, tests, mutants) is ever executed on the host. Validation
runs inside containers started with `--network none`, resource limits and a hard
timeout; Harbor itself drives the official nop/oracle checks.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from ..core.config import settings


@dataclass
class ExecResult:
    returncode: int
    stdout: str
    stderr: str
    duration_s: float
    timed_out: bool = False
    command: list[str] = field(default_factory=list)

    def tail(self, n: int = 4000) -> str:
        return (self.stdout + ("\n" + self.stderr if self.stderr else ""))[-n:]


def _run(cmd: list[str], timeout: int, cwd: Path | None = None, env: dict | None = None) -> ExecResult:
    start = time.time()
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=timeout, cwd=str(cwd) if cwd else None, env=env)
        return ExecResult(p.returncode, p.stdout, p.stderr, time.time() - start, command=cmd)
    except subprocess.TimeoutExpired as e:
        def _t(x):
            return x.decode("utf-8", "replace") if isinstance(x, bytes) else (x or "")
        return ExecResult(124, _t(e.stdout), _t(e.stderr) + "\n[timeout]", time.time() - start, True, cmd)


def docker_available() -> tuple[bool, str]:
    try:
        r = _run([settings.docker_bin, "info", "--format", "{{.ServerVersion}} ({{.OSType}})"], 30)
    except FileNotFoundError:
        return False, "docker CLI not found"
    if r.returncode != 0:
        return False, (r.stderr or r.stdout).strip()[:300]
    return True, r.stdout.strip()


def harbor_version() -> str | None:
    try:
        r = _run([settings.harbor_bin, "--version"], 60)
    except FileNotFoundError:
        return None
    return r.stdout.strip() if r.returncode == 0 else None


# ---------------------------------------------------------------- Dockerfile ----
def environment_dockerfile(repo: dict) -> str:
    """Dockerfile shared by the Harbor tasks and the local validation image.

    The pinned commit is fetched by SHA and verified inside the build, so the
    environment can never silently drift from the recorded baseline.
    """
    sha = repo["pinned_sha"]
    return f"""FROM python:3.12-slim

ENV PIP_NO_CACHE_DIR=1 \\
    PIP_DISABLE_PIP_VERSION_CHECK=1 \\
    PYTHONDONTWRITEBYTECODE=1 \\
    PYTHONUNBUFFERED=1

RUN apt-get update \\
    && apt-get install -y --no-install-recommends git ca-certificates patch less \\
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app/repo

# Baseline: {repo['url']} @ {sha}
RUN git init -q . \\
    && git remote add origin {repo['clone_url']} \\
    && git fetch -q --depth 1 origin {sha} \\
    && git checkout -q --detach FETCH_HEAD \\
    && test "$(git rev-parse HEAD)" = "{sha}" \\
    && git config user.email prism@example.invalid \\
    && git config user.name prism

RUN pip install -e . "pytest==8.4.1"
"""


def image_tag(repo: dict) -> str:
    return f"prism-{repo['name']}-base:{repo['pinned_sha'][:12]}"


def build_base_image(repo: dict, log=None) -> ExecResult:
    log = log or (lambda *_a, **_k: None)
    tag = image_tag(repo)
    ctx = settings.work_dir / "base-image"
    ctx.mkdir(parents=True, exist_ok=True)
    (ctx / "Dockerfile").write_text(environment_dockerfile(repo), encoding="utf-8")
    log("info", f"docker build -t {tag} (pinned commit fetched inside the image)")
    return _run([settings.docker_bin, "build", "-q", "-t", tag, str(ctx)], settings.docker_build_timeout)


def run_in_container(image: str, command: list[str], mounts: dict[Path, str] | None = None,
                     timeout: int | None = None, network: str = "none", env: dict | None = None) -> ExecResult:
    """Run `command` in a throw-away container with no network and resource limits."""
    name = f"prism-{uuid.uuid4().hex[:10]}"
    cmd = [settings.docker_bin, "run", "--rm", "--name", name, "--network", network,
           "--memory", settings.container_memory, "--cpus", settings.container_cpus,
           "--pids-limit", "512", "--cap-drop", "ALL", "--security-opt", "no-new-privileges"]
    for host, target in (mounts or {}).items():
        cmd += ["-v", f"{Path(host).resolve()}:{target}:ro"]
    for k, v in (env or {}).items():
        cmd += ["-e", f"{k}={v}"]
    cmd += [image, *command]
    res = _run(cmd, (timeout or settings.test_timeout) + 30)
    if res.timed_out:
        _run([settings.docker_bin, "kill", name], 30)
    return res


# ----------------------------------------------------------------- Harbor -------
def run_harbor(task_dir: Path, agent: str, out_dir: Path) -> dict:
    """`harbor run -p <task_dir> -a <agent> -k 1 -o <out_dir> --no-delete -y`.

    Returns the exact command, the process outcome and the parsed reward (None if
    Harbor produced no verifier result).
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [settings.harbor_bin, "run", "-p", str(task_dir), "-a", agent, "-k", "1",
           "-o", str(out_dir), "--no-delete", "-y"]
    res = _run(cmd, settings.harbor_timeout)
    reward, trial = parse_harbor_reward(out_dir)
    return {
        "command": " ".join(cmd), "agent": agent, "returncode": res.returncode,
        "timed_out": res.timed_out, "duration_s": round(res.duration_s, 1),
        "reward": reward, "trial": trial, "out_dir": str(out_dir),
        "log_tail": ansi_strip(res.tail(6000)),
    }


_ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07")


def ansi_strip(text: str) -> str:
    return _ANSI.sub("", text)


def parse_harbor_reward(out_dir: Path) -> tuple[float | None, dict]:
    """Find the single trial result.json under the job dir and read its reward."""
    best = None
    for p in sorted(out_dir.rglob("result.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        vr = data.get("verifier_result")
        if isinstance(vr, dict) or data.get("exception_info") is not None:
            best = (p, data)
    if not best:
        return None, {}
    p, data = best
    rewards = (data.get("verifier_result") or {}).get("rewards") or {}
    reward = rewards.get("reward")
    if reward is None and rewards:
        reward = next(iter(rewards.values()))
    trial = {"result_path": str(p), "trial_name": data.get("trial_name"),
             "exception": data.get("exception_info"), "rewards": rewards}
    return (float(reward) if reward is not None else None), trial


def cleanup_dir(path: Path) -> None:
    shutil.rmtree(path, ignore_errors=True)
