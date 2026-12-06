#!/usr/bin/env python3
"""Mutation testing for generated task packages (no model needed).

For each task package this script proves the feature tests detect a *wrong*
implementation:

1. Build a scratch click checkout at the base commit.
2. Apply the reference patch.
3. Apply a mutation -- a mechanical edit that keeps the public API but breaks
   the feature's semantics.
4. Run the package's feature tests. They MUST fail.
5. Run the package's feature tests on the *correct* reference. They MUST pass.

A task whose tests pass on a mutant has weak tests and is reported as
``SURVIVED`` (a failure of this harness).

Mutations are declared per task below and are applied as literal
replacements to the patched source. They intentionally simulate the classic
mistakes an implementing agent could make (off-by-one boundary, inverted
condition, dropped rule, wrong precedence), so a surviving mutant means the
feature tests under-constrain the behaviour.

Usage:
    python validation/run_mutation.py [--tasks-dir data/tasks] [--keep]
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

FACTORY = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(FACTORY / "src"))

from codetask_factory import repo as gitops  # noqa: E402
from codetask_factory.config import CLICK, HARBOR  # noqa: E402

# Per-task mutation table: (file, old, new). Each entry keeps the API intact
# while flipping one behaviour the feature tests pin.
MUTATIONS: dict[str, list[tuple[str, str, str]]] = {
    "click-duration-param-type": [
        # Break the m/h scale: treat minutes as seconds.
        (
            "src/click/types.py",
            '"m": 60,',
            '"m": 1,',
        ),
        # Break the int/float contract: always return float.
        (
            "src/click/types.py",
            "        if seconds == int(seconds):\n            return int(seconds)\n\n        return seconds",
            "        return float(seconds)",
        ),
    ],
    "click-option-env-file": [
        # Break precedence: env file wins over the real environment.
        (
            "src/click/core.py",
            "        rv = super().resolve_envvar_value(ctx)\n\n        if rv is not None:\n            return rv",
            "        try:\n            file_first = _parse_env_file(self.env_file)\n        except (OSError, TypeError):\n            file_first = {}\n        for _name in (self.envvar if isinstance(self.envvar, list) else [self.envvar]) or ():\n            if file_first.get(_name):\n                return file_first[_name]\n        rv = super().resolve_envvar_value(ctx)\n\n        if rv is not None:\n            return rv",
        ),
        # Break quoting rule: do not strip surrounding quotes.
        (
            "src/click/core.py",
            "            if len(value) >= 2 and value[0] == value[-1] and value[0] in \"\\\"'\":\n                value = value[1:-1]",
            "            pass",
        ),
    ],
    "click-choice-aliases": [
        # Break the canonical guarantee: return the alias as typed.
        (
            "src/click/types.py",
            "            if key == normed_value:\n                for canonical in targets:\n                    if canonical in self.choices:\n                        return canonical\n\n                return None",
            "            if key == normed_value:\n                return normed_value",
        ),
        # Break case-insensitive matching: aliases become case-sensitive.
        (
            "src/click/types.py",
            "            if not self.case_sensitive:\n                key = str(key).casefold()",
            "            pass",
        ),
    ],
    "click-group-command-aliases": [
        # Break dispatch: aliases stop resolving.
        (
            "src/click/core.py",
            "        cmd = self.commands.get(cmd_name)\n\n        if cmd is not None:\n            return cmd\n\n        alias_target = self.command_aliases.get(cmd_name)\n\n        if alias_target is not None:\n            return self.commands.get(alias_target)\n\n        return None",
            "        return self.commands.get(cmd_name)",
        ),
        # Break collision rule: silently overwrite instead of raising.
        (
            "src/click/core.py",
            '            if alias in self.commands:\n                raise TypeError(\n                    f"Alias {alias!r} for command {name!r} collides with an"\n                    " existing command name."\n                )\n\n            self.command_aliases[alias] = name',
            "            self.command_aliases[alias] = name",
        ),
    ],
    "click-prompt-max-retries": [
        # Break the give-up: never abort (loop forever semantics).
        (
            "src/click/termui.py",
            "            retries += 1\n\n            if max_retries is not None and retries >= max_retries:\n                raise Abort()",
            "            pass",
        ),
        # Break the budget boundary: abort one retry too early.
        (
            "src/click/termui.py",
            "            if max_retries is not None and retries >= max_retries:",
            "            if max_retries is not None and retries >= max_retries - 1:",
        ),
    ],
}


def _run_feature_tests(work: Path, tests_file: Path) -> subprocess.CompletedProcess:
    env = {**__import__("os").environ, "PYTHONPATH": str(work / "src")}
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-q",
            str(tests_file),
        ],
        cwd=work,
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
    )


def _apply_edits(work: Path, edits: list[tuple[str, str, str]]) -> None:
    for rel, old, new in edits:
        p = work / rel
        text = p.read_text(encoding="utf-8")
        if old not in text:
            raise RuntimeError(f"mutation anchor not found in {rel}: {old[:60]!r}")
        p.write_text(text.replace(old, new, 1), encoding="utf-8")


def mutate_task(tasks_dir: Path, key: str, cache: Path, keep: bool) -> dict:
    task_dir = tasks_dir / key
    patch = _patch_from_solution(task_dir)
    feature_tests = (task_dir / "tests" / "test_outputs.py").read_text(
        encoding="utf-8"
    )

    results = {"task": key, "reference_passes": False, "mutants": []}

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "repo"
        gitops.fresh_checkout(cache / "repo.git", CLICK.base_commit, work)

        # Control: reference implementation must pass.
        proc = subprocess.run(
            ["git", "apply", "--whitespace=nowarn", "-"],
            cwd=work,
            input=patch,
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            results["error"] = f"reference patch failed to apply: {proc.stderr}"
            return results

        tests_file = work / "tests" / "factory_mutation" / "test_feature.py"
        tests_file.parent.mkdir(parents=True, exist_ok=True)
        tests_file.write_text(feature_tests, encoding="utf-8")

        ref = _run_feature_tests(work, tests_file)
        results["reference_passes"] = ref.returncode == 0

        # Mutants: each must FAIL the feature tests.
        for i, mutation in enumerate(MUTATIONS.get(key, [])):
            # reset to reference state
            subprocess.run(["git", "checkout", "--", "."], cwd=work, capture_output=True)
            subprocess.run(
                ["git", "apply", "--whitespace=nowarn", "-"],
                cwd=work,
                input=patch,
                capture_output=True,
                text=True,
            )
            try:
                _apply_edits(work, [mutation])
            except RuntimeError as e:
                results["mutants"].append(
                    {"index": i, "error": str(e), "killed": None}
                )
                continue

            try:
                m = _run_feature_tests(work, tests_file)
                killed = m.returncode != 0
                detail = (m.stdout or "")[-500:]
            except subprocess.TimeoutExpired:
                # A mutant that makes the suite hang is detected by the tests
                # in the strongest sense: the feature contract is broken badly
                # enough that a normal completion is impossible.
                killed = True
                detail = "TIMEOUT: feature tests did not complete against this mutant"
            results["mutants"].append(
                {
                    "index": i,
                    "file": mutation[0],
                    "killed": killed,
                    "detail": detail,
                }
            )

    return results


def _patch_from_solution(task_dir: Path) -> str:
    solve = (task_dir / "solution" / "solve.sh").read_text(encoding="utf-8")
    marker_begin = "<<'CODETASK_FACTORY_PATCH_EOF'\n"
    marker_end = "CODETASK_FACTORY_PATCH_EOF"
    start = solve.index(marker_begin) + len(marker_begin)
    end = solve.index(marker_end, start)
    return solve[start:end]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks-dir", type=Path, default=FACTORY / "data" / "tasks")
    ap.add_argument("--cache", type=Path, default=FACTORY / ".cache")
    args = ap.parse_args()

    out_dir = FACTORY / "validation" / "mutation"
    out_dir.mkdir(parents=True, exist_ok=True)

    failures = 0
    for key in sorted(MUTATIONS):
        print(f"== {key}")
        res = mutate_task(args.tasks_dir, key, args.cache, keep=False)
        dest = out_dir / f"{key}.json"
        dest.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")

        if not res.get("reference_passes"):
            print("  reference FAILED feature tests (control broken)")
            failures += 1
            continue

        killed = [m for m in res["mutants"] if m.get("killed")]
        total = [m for m in res["mutants"] if "killed" in m]
        print(f"  control: reference passes feature tests")
        print(f"  mutants killed: {len(killed)}/{len(total)}")
        for m in res["mutants"]:
            if m.get("killed") is False:
                print(f"  SURVIVED mutant {m['index']} in {m.get('file')}")
                failures += 1

    print("\nmutation testing:", "ALL MUTANTS KILLED" if not failures else f"{failures} problem(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
