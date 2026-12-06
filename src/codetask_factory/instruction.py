"""Renders ``instruction.md``: the only file the evaluated agent sees."""

from __future__ import annotations

from .config import RepoConfig
from .models import Blueprint

_TEMPLATE = """\
# {title}

{motivation}

You are working in a checkout of [{slug}]({url}) at commit
`{base_commit}` (tag `{ref}`). All {lang} tests for the existing code base pass
at this commit. Your job is to implement the feature described below so that
the hidden acceptance tests for it pass **and** every existing test keeps
passing.

## Requirements

{spec}

{notes}## Constraints

- Do not modify or delete existing tests. New behaviour is judged by tests
  that are added on top of the repository at the recorded commit.
- Work only with the repository's own language and its existing dependencies;
  do not add new third-party dependencies.
- The feature must be delivered as normal library code in this repository, in
  the same style as the surrounding code (docstrings, typing, error handling).
"""


def render_instruction(bp: Blueprint, cfg: RepoConfig) -> str:
    spec = "\n".join(f"{i}. {line}" for i, line in enumerate(bp.spec, 1))

    if bp.notes:
        notes = (
            "## Hints\n\n"
            + "\n".join(f"- {n}" for n in bp.notes)
            + "\n\n"
        )
    else:
        notes = ""

    return _TEMPLATE.format(
        title=bp.title,
        motivation=bp.motivation,
        slug=cfg.slug,
        url=cfg.url,
        base_commit=cfg.base_commit,
        ref=cfg.ref,
        lang=cfg.language,
        spec=spec,
        notes=notes,
    )
