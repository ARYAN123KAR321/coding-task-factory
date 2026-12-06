"""Git operations: baseline checkout and reference patch generation."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


class GitError(RuntimeError):
    pass


def run_git(args: list[str], cwd: Path) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise GitError(
            f"git {' '.join(args)} failed in {cwd} "
            f"(exit {proc.returncode}):\n{proc.stderr.strip()}"
        )
    return proc.stdout


def ensure_clone(url: str, dest: Path, *, depth: int | None = None) -> Path:
    """Clone ``url`` to ``dest`` if not already present."""
    if (dest / ".git").exists():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        shutil.rmtree(dest)
    args = ["clone", "--quiet"]
    if depth:
        args += ["--depth", str(depth)]
    args += [url, str(dest)]
    run_git(args, dest.parent)
    return dest


def resolve_commit(repo: Path, ref: str) -> str:
    """Full 40-char commit hash that ``ref`` points at.

    Tags are dereferenced: an annotated tag object is not a commit, so
    ``rev-parse <tag>`` would record the wrong identifier in ``task.toml``.
    """
    out = run_git(["rev-list", "-n", "1", ref], repo).strip()
    if not out:
        raise GitError(f"cannot resolve {ref!r} to a commit in {repo}")
    return out.splitlines()[0]


@dataclass
class Checkout:
    """A scratch working tree pinned at the baseline commit."""

    path: Path
    base_commit: str


def fresh_checkout(repo: Path, base_commit: str, dest: Path) -> Checkout:
    """Create a clean worktree of ``repo`` at ``base_commit``.

    ``git worktree`` keeps the object store shared (fast, no re-download) while
    giving each blueprint an independent, pristine tree to edit.
    """
    if dest.exists():
        run_git(["worktree", "remove", "--force", str(dest)], repo)
        if dest.exists():
            shutil.rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    run_git(["worktree", "add", "--detach", "--force", str(dest), base_commit], repo)
    head = run_git(["rev-parse", "HEAD"], dest).strip()
    if head != base_commit:
        raise GitError(f"worktree HEAD {head} != base commit {base_commit}")
    return Checkout(path=dest, base_commit=base_commit)


def remove_checkout(repo: Path, dest: Path) -> None:
    if dest.exists():
        run_git(["worktree", "remove", "--force", str(dest)], repo)
    run_git(["worktree", "prune"], repo)


def pristine_export(repo: Path, commit: str, dest: Path) -> Path:
    """Export a clean tree of ``commit`` into ``dest`` (no .git).

    Used as the Docker build context so the environment image contains exactly
    the baseline commit -- never any blueprint edits that happen to be sitting
    in a worktree. ``git archive`` reads only from the object store, so the
    result is pristine by construction.
    """
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        ["git", "archive", "--format=tar", commit],
        cwd=repo,
        capture_output=True,
    )
    if proc.returncode != 0:
        raise GitError(f"git archive failed: {proc.stderr.decode()}")
    subprocess.run(["tar", "-x", "-C", str(dest)], input=proc.stdout, check=True)
    return dest


def dirty_files(work: Path) -> list[str]:
    """Paths modified or added relative to the baseline commit."""
    out = run_git(["status", "--porcelain", "--untracked-files=all"], work)
    paths = []
    for line in out.splitlines():
        if not line.strip():
            continue
        paths.append(line[3:].strip())
    return sorted(paths)


def make_patch(work: Path, base_commit: str) -> str:
    """Unified diff of the working tree against ``base_commit``.

    Untracked files are staged intent-only so they appear in the diff without
    creating a commit, keeping the scratch tree replayable.
    """
    untracked = [
        line[3:].strip()
        for line in run_git(
            ["status", "--porcelain", "--untracked-files=all"], work
        ).splitlines()
        if line.startswith("?? ")
    ]
    if untracked:
        run_git(["add", "--intent-to-add", "--", *untracked], work)
    return run_git(["diff", "--binary", base_commit, "--"], work)


def apply_patch_check(work: Path, patch: str) -> bool:
    """True if ``patch`` applies cleanly to a pristine tree at ``work``."""
    proc = subprocess.run(
        ["git", "apply", "--check", "--whitespace=nowarn", "-"],
        cwd=work,
        input=patch,
        capture_output=True,
        text=True,
    )
    return proc.returncode == 0


def run_tests(
    work: Path, command: list[str], env: dict[str, str] | None = None, timeout: int = 900
) -> subprocess.CompletedProcess:
    import os

    run_env = {**os.environ, **(env or {})}
    return subprocess.run(
        command,
        cwd=work,
        capture_output=True,
        text=True,
        env=run_env,
        timeout=timeout,
    )
