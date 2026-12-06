"""Git integration: cloning, pinned-commit verification, isolated exports, patch handling.

All operations shell out to the git CLI with an argument list (never a shell string).
The baseline clone is only ever read; patches are applied inside throw-away exports.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

SHA_RE = re.compile(r"^[0-9a-f]{40}$")


class GitError(RuntimeError):
    pass


def git(args: list[str], cwd: Path | None = None, check: bool = True, input: str | None = None,
        timeout: int = 600) -> subprocess.CompletedProcess:
    """Run git in binary mode (no newline translation: patches must reach git byte-exact)."""
    proc = subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "core.safecrlf=false", *args],
                          cwd=str(cwd) if cwd else None, capture_output=True,
                          input=input.encode("utf-8") if input is not None else None, timeout=timeout)
    proc = subprocess.CompletedProcess(proc.args, proc.returncode,
                                       proc.stdout.decode("utf-8", "replace"), proc.stderr.decode("utf-8", "replace"))
    if check and proc.returncode != 0:
        raise GitError(f"git {' '.join(args)} failed ({proc.returncode}): {proc.stderr.strip() or proc.stdout.strip()}")
    return proc


def ensure_clone(clone_url: str, dest: Path, log=None) -> dict:
    """Clone `clone_url` into `dest` if it is not already a git checkout."""
    log = log or (lambda *_a, **_k: None)
    if (dest / ".git").exists():
        log("info", f"Repository already cloned at {dest}")
        git(["fetch", "--tags", "--quiet", "origin"], cwd=dest, check=False)
        return {"cloned": False, "path": str(dest)}
    dest.parent.mkdir(parents=True, exist_ok=True)
    log("info", f"git clone {clone_url} -> {dest}")
    git(["clone", "--quiet", clone_url, str(dest)])
    git(["config", "core.autocrlf", "false"], cwd=dest)
    return {"cloned": True, "path": str(dest)}


def verify_baseline(repo: Path, expected_sha: str, expected_url: str | None = None) -> dict:
    """Check out the pinned commit (detached) and prove the working tree is pristine.

    Raises GitError if the pinned SHA is malformed, missing, or if HEAD/worktree differ.
    """
    if not SHA_RE.match(expected_sha):
        raise GitError(f"Pinned SHA must be 40 lowercase hex chars, got {expected_sha!r}")
    exists = git(["cat-file", "-e", f"{expected_sha}^{{commit}}"], cwd=repo, check=False)
    if exists.returncode != 0:
        git(["fetch", "--quiet", "origin", expected_sha], cwd=repo, check=False)
        exists = git(["cat-file", "-e", f"{expected_sha}^{{commit}}"], cwd=repo, check=False)
        if exists.returncode != 0:
            raise GitError(f"Pinned commit {expected_sha} not found in {repo}")
    git(["checkout", "--quiet", "--detach", "--force", expected_sha], cwd=repo)
    head = git(["rev-parse", "HEAD"], cwd=repo).stdout.strip()
    status = git(["status", "--porcelain", "--untracked-files=all"], cwd=repo).stdout.strip()
    tags = git(["tag", "--points-at", "HEAD"], cwd=repo).stdout.split()
    subject = git(["log", "-1", "--format=%s", "HEAD"], cwd=repo).stdout.strip()
    date = git(["log", "-1", "--format=%cI", "HEAD"], cwd=repo).stdout.strip()
    remote = git(["remote", "get-url", "origin"], cwd=repo, check=False).stdout.strip()
    result = {
        "head": head, "expected": expected_sha, "head_matches_pin": head == expected_sha,
        "sha_is_40_hex": bool(SHA_RE.match(head)), "worktree_clean": status == "",
        "dirty_files": status.splitlines()[:20], "tags": tags, "subject": subject,
        "commit_date": date, "remote_url": remote,
        "remote_matches": (expected_url is None) or remote.rstrip("/").removesuffix(".git") == expected_url.rstrip("/"),
        "license_file": next((p.name for p in repo.iterdir() if p.name.upper().startswith("LICENSE")), None),
    }
    if not (result["head_matches_pin"] and result["worktree_clean"]):
        raise GitError(f"Baseline verification failed: {result}")
    return result


def export_worktree(repo: Path, sha: str, dest: Path | None = None) -> Path:
    """Create an isolated, pristine checkout of `sha` (independent clone, no shared state)."""
    dest = dest or Path(tempfile.mkdtemp(prefix="prism-wt-"))
    if dest.exists():
        shutil.rmtree(dest, ignore_errors=True)
    git(["clone", "--quiet", "--no-checkout", "--local", str(repo), str(dest)])
    git(["config", "core.autocrlf", "false"], cwd=dest)
    git(["checkout", "--quiet", "--detach", sha], cwd=dest)
    return dest


def remove_tree(path: Path) -> None:
    def _onerror(func, p, _exc):  # read-only files inside .git on Windows
        try:
            Path(p).chmod(0o700)
            func(p)
        except Exception:
            pass
    shutil.rmtree(path, ignore_errors=False, onerror=_onerror) if path.exists() else None


def check_patch(worktree: Path, patch_text: str) -> tuple[bool, str]:
    proc = git(["apply", "--check", "--whitespace=nowarn", "-"], cwd=worktree, input=patch_text, check=False)
    return proc.returncode == 0, (proc.stderr or proc.stdout).strip()


def apply_patch(worktree: Path, patch_text: str) -> None:
    git(["apply", "--whitespace=nowarn", "-"], cwd=worktree, input=patch_text)


def patch_files(patch_text: str) -> list[str]:
    return [m.group(1) for m in re.finditer(r"^diff --git a/(\S+) b/", patch_text, re.M)]


def patch_added_ranges(patch_text: str) -> dict[str, list[tuple[int, int]]]:
    """Map file -> list of (start_line, end_line) of added lines in the *new* file."""
    ranges: dict[str, list[tuple[int, int]]] = {}
    current = None
    new_line = 0
    run_start = None
    for line in patch_text.splitlines():
        if line.startswith("diff --git"):
            current = line.split(" b/", 1)[1].strip()
            ranges.setdefault(current, [])
            run_start = None
        elif line.startswith("@@"):
            if run_start is not None and current:
                ranges[current].append((run_start, new_line - 1))
                run_start = None
            m = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)", line)
            new_line = int(m.group(1)) if m else 0
        elif current and line.startswith("+") and not line.startswith("+++"):
            if run_start is None:
                run_start = new_line
            new_line += 1
        elif current and line.startswith("-") and not line.startswith("---"):
            if run_start is not None:
                ranges[current].append((run_start, new_line - 1))
                run_start = None
        elif current and (line.startswith(" ") or line == ""):
            if run_start is not None:
                ranges[current].append((run_start, new_line - 1))
                run_start = None
            new_line += 1
    if run_start is not None and current:
        ranges[current].append((run_start, new_line - 1))
    return {f: r for f, r in ranges.items() if r}


def file_exists_at(repo: Path, sha: str, path: str) -> bool:
    return git(["cat-file", "-e", f"{sha}:{path}"], cwd=repo, check=False).returncode == 0
