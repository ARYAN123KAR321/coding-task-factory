"""Command line entry point: ``codetask-factory generate``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .blueprints import BLUEPRINTS
from .config import CLICK, HARBOR
from .pipeline import run_pipeline


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="codetask-factory",
        description=(
            "Generate Harbor task packages (feature-development tasks) from a "
            "baseline repository checkout."
        ),
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("tasks"),
        help="Directory the generated task packages are written to.",
    )
    parser.add_argument(
        "--work",
        type=Path,
        default=Path(".work"),
        help="Scratch directory for generation worktrees.",
    )
    parser.add_argument(
        "--cache",
        type=Path,
        default=Path(".cache"),
        help="Directory for the repository clone cache.",
    )
    parser.add_argument(
        "--only",
        action="append",
        help="Generate only the named blueprint(s); repeatable.",
    )
    args = parser.parse_args(argv)

    selected = BLUEPRINTS
    if args.only:
        wanted = set(args.only)
        selected = [bp for bp in BLUEPRINTS if bp.key in wanted]
        missing = wanted - {bp.key for bp in selected}
        if missing:
            parser.error(f"unknown blueprint(s): {sorted(missing)}")

    results = run_pipeline(
        cfg=CLICK,
        harbor=HARBOR,
        blueprints=selected,
        out_dir=args.out.resolve(),
        work_root=args.work.resolve(),
        cache_dir=args.cache.resolve(),
    )

    failed = 0
    print()
    for r in results:
        if r.ok:
            print(f"  OK   {r.blueprint:32s} -> {r.task_dir}")
        else:
            failed += 1
            first = r.detail.splitlines()[0] if r.detail else ""
            print(f"  FAIL {r.blueprint:32s} [{r.stage}] {first}")

    ok = sum(1 for r in results if r.ok)
    print(f"\n{ok}/{len(results)} task packages generated in {args.out}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
