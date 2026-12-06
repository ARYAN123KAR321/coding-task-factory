"""The task factory pipeline: repository -> validated Harbor task packages.

Stages
------
1. **Acquire**   clone (once) and resolve the baseline commit.
2. **Generate**  for each blueprint: fresh worktree, apply deterministic edits,
                 run the repo's own test suite *with the feature tests added*,
                 diff against baseline.
3. **Package**   write the Harbor task directory (instruction, Dockerfile,
                 solution patch, feature + regression tests, metadata).
4. **Gate**      locally verify each patch applies to a pristine tree and that
                 the feature tests fail without it (mutation-lite), so a broken
                 blueprint never reaches ``harbor run``.

The result is a dataset directory of 5 task packages, each tagged to the same
real base commit where all existing tests pass.
"""

from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from .apply import AnchorError, apply_blueprint
from .config import HarborConfig, RepoConfig
from .models import Blueprint
from .package import write_task_package
from . import repo as gitops


@dataclass
class BlueprintResult:
    blueprint: str
    ok: bool
    stage: str
    detail: str = ""
    task_dir: Path | None = None
    # Evidence for the validation report.
    patch_bytes: int = 0
    touched_files: list[str] = field(default_factory=list)
    f2p_node_ids: list[str] = field(default_factory=list)


def _python() -> str:
    """The interpreter that owns the site-packages the factory builds against."""
    return sys.executable


def _test_cmd(cfg: RepoConfig, extra: list[str]) -> list[str]:
    return [_python(), "-m", "pytest", "-p", "no:cacheprovider", *extra]


def _work_env(cfg: RepoConfig, work: Path) -> dict[str, str]:
    """Importable-`click` environment: point ``PYTHONPATH`` at the worktree.

    This mirrors the container recipe (`COPY repo/ /app` + editable install)
    in the simplest faithful way: the worktree's source root is put first on
    the import path, so `import click` always resolves to *this* checkout's
    code. A pre-existing editable install elsewhere can therefore not leak in.

    Returns a full environment dict (current process env plus PYTHONPATH) so
    it can be passed straight to a subprocess.
    """
    import os

    src_root = work / cfg.pythonpath
    return {**os.environ, "PYTHONPATH": str(src_root)}


def _collect_feature_node_ids(test_source: str) -> list[str]:
    """Top-level feature test function names (parametrized ids are produced at
    runtime, so the bare name is recorded; SWE-bench-style matching uses
    `::test_name` prefixes)."""
    import ast

    ids = []
    for node in ast.parse(test_source).body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            ids.append(node.name)
    return ids


def _existing_test_files(work: Path, cfg: RepoConfig) -> list[str]:
    """Relative paths of the repository's own test files (for pass_to_pass)."""
    base = work / cfg.test_dir
    return sorted(
        str(p.relative_to(work))
        for p in base.rglob("test_*.py")
        if p.is_file()
    )


def collect_baseline_p2p(
    work: Path, cfg: RepoConfig, files: list[str], work_env: dict[str, str]
) -> list[str]:
    """Node ids of the existing tests, collected at the pristine baseline.

    These are the pass_to_pass set: tests that already pass at the base commit
    and must keep passing after the feature is implemented. Ids are collected
    from the repository root, so they are repo-relative (``tests/test_x.py::t``)
    exactly as they will be resolved in the container.
    """
    args = _test_cmd(cfg, ["--collect-only", "-q", "--continue-on-collection-errors"])
    args = args + files
    proc = subprocess.run(
        args, cwd=work, capture_output=True, text=True, env=work_env
    )
    ids: list[str] = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if "::" in line and not line.startswith("="):
            ids.append(line)
    return ids


def generate_one(
    bp: Blueprint,
    repo: Path,
    cfg: RepoConfig,
    harbor: HarborConfig,
    work_root: Path,
    out_dir: Path,
) -> BlueprintResult:
    """Generate and gate a single task package from ``bp``."""
    work = work_root / bp.key

    try:
        checkout = gitops.fresh_checkout(repo, cfg.base_commit, work)
    except gitops.GitError as e:
        return BlueprintResult(bp.key, False, "checkout", str(e))

    work_env = _work_env(cfg, work)

    # Pass-to-pass set: the repository's own existing tests, collected while
    # the tree is still pristine (before any factory scratch dir exists).
    existing_files = _existing_test_files(work, cfg)
    p2p = collect_baseline_p2p(work, cfg, existing_files, work_env)

    try:
        # 1. New-behaviour gate: feature tests must FAIL at the pristine base.
        tests_dir = work / cfg.test_dir / "factory_feature_tests"
        tests_dir.mkdir(parents=True, exist_ok=True)
        (tests_dir / "test_feature.py").write_text(bp.feature_tests, encoding="utf-8")

        proc = gitops.run_tests(
            work,
            _test_cmd(cfg, [f"{cfg.test_dir}/factory_feature_tests", "-q"]),
            work_env,
        )
        if proc.returncode == 0:
            return BlueprintResult(
                bp.key,
                False,
                "new-behaviour-gate",
                "feature tests unexpectedly pass at the pristine base commit; "
                "the blueprint does not describe new behaviour",
            )

        # 2. Apply the reference implementation.
        (tests_dir / "test_feature.py").unlink()
        tests_dir.rmdir()
        apply_blueprint(work, bp)
    except AnchorError as e:
        return BlueprintResult(bp.key, False, "apply", str(e))
    except SyntaxError as e:
        return BlueprintResult(bp.key, False, "apply", f"syntax error: {e}")

    # 3. Green gate: the FULL suite -- every existing test plus the feature
    #    tests -- passes with the reference implementation applied. This is the
    #    strongest local guarantee that the patch does not break the baseline.
    feat_dir = work / cfg.test_dir / "factory_feature_tests"
    feat_dir.mkdir(exist_ok=True)
    (feat_dir / "test_feature.py").write_text(bp.feature_tests, encoding="utf-8")
    try:
        proc = gitops.run_tests(work, _test_cmd(cfg, []), work_env)
    except subprocess.TimeoutExpired:
        return BlueprintResult(bp.key, False, "full-suite", "timed out")

    if proc.returncode != 0:
        tail = "\n".join(proc.stdout.splitlines()[-40:])
        return BlueprintResult(bp.key, False, "full-suite", tail)

    # Drop the scratch feature test file: the package ships it under tests/.
    (feat_dir / "test_feature.py").unlink()
    feat_dir.rmdir()

    patch = gitops.make_patch(work, cfg.base_commit)
    if not patch.strip():
        return BlueprintResult(bp.key, False, "diff", "reference patch is empty")

    # 4. Patch replay gate: the patch must apply to a pristine checkout.
    replay = work_root / f"{bp.key}-replay"
    try:
        gitops.fresh_checkout(repo, cfg.base_commit, replay)
        if not gitops.apply_patch_check(replay, patch):
            return BlueprintResult(
                bp.key,
                False,
                "patch-replay",
                "patch does not apply cleanly to a pristine baseline",
            )
    finally:
        gitops.remove_checkout(repo, replay)

    # 5. Package it.
    task_dir = write_task_package(
        out_dir=out_dir,
        bp=bp,
        cfg=cfg,
        harbor=harbor,
        patch=patch,
        repo_src=gitops.pristine_export(repo, cfg.base_commit, work_root / f"{bp.key}-pristine"),
        p2p_node_ids=p2p,
    )

    touched = gitops.dirty_files(work)
    return BlueprintResult(
        bp.key,
        True,
        "packaged",
        task_dir=task_dir,
        patch_bytes=len(patch.encode()),
        touched_files=touched,
        f2p_node_ids=_collect_feature_node_ids(bp.feature_tests),
    )


def run_pipeline(
    cfg: RepoConfig,
    harbor: HarborConfig,
    blueprints: list[Blueprint],
    out_dir: Path,
    work_root: Path,
    cache_dir: Path,
) -> list[BlueprintResult]:
    """Run the whole factory; returns per-blueprint outcomes."""
    out_dir.mkdir(parents=True, exist_ok=True)
    work_root.mkdir(parents=True, exist_ok=True)

    repo = gitops.ensure_clone(cfg.url, cache_dir / "repo.git")

    commit = gitops.resolve_commit(repo, cfg.ref)
    if commit != cfg.base_commit:
        raise RuntimeError(
            f"{cfg.ref!r} now resolves to {commit}, but the factory is pinned "
            f"to {cfg.base_commit}. Update the RepoConfig deliberately."
        )

    results = []
    for bp in blueprints:
        results.append(
            generate_one(bp, repo, cfg, harbor, work_root, out_dir)
        )

    manifest = {
        "repository": cfg.slug,
        "base_commit": cfg.base_commit,
        "base_ref": cfg.ref,
        "tasks": [
            {
                "blueprint": r.blueprint,
                "ok": r.ok,
                "stage": r.stage,
                "detail": r.detail[:2000],
                "task_dir": str(r.task_dir) if r.task_dir else None,
                "patch_bytes": r.patch_bytes,
                "touched_files": r.touched_files,
            }
            for r in results
        ],
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return results
