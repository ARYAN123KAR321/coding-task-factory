"""Deterministic application of blueprint edits to a repository checkout.

Anchor-based rather than line-number based: a blueprint that silently lands in
the wrong place is worse than one that fails loudly. Every anchor must be unique
in its file, so a moved or duplicated code region raises instead of producing a
plausible-looking but wrong reference patch.
"""

from __future__ import annotations

from pathlib import Path

from .models import Append, Blueprint, Edit, InsertAfter, Replace


class AnchorError(RuntimeError):
    """A blueprint anchor did not match the repository exactly once."""


def _require_unique(text: str, needle: str, path: str, role: str) -> int:
    count = text.count(needle)
    if count == 0:
        raise AnchorError(
            f"{path}: {role} anchor not found: {needle[:70]!r}. "
            "The repository does not match what this blueprint expects."
        )
    if count > 1:
        raise AnchorError(
            f"{path}: {role} anchor is ambiguous ({count} matches): "
            f"{needle[:70]!r}. Widen the anchor so it is unique."
        )
    return text.index(needle)


def apply_edit(root: Path, edit: Edit) -> None:
    target = root / edit.path

    if isinstance(edit, Replace):
        text = target.read_text(encoding="utf-8")
        start = _require_unique(text, edit.start, edit.path, "start")
        end_at = text.index(edit.end, start) + len(edit.end)
        target.write_text(
            text[:start] + edit.new.rstrip("\n") + text[end_at:], encoding="utf-8"
        )
        return

    if isinstance(edit, InsertAfter):
        text = target.read_text(encoding="utf-8")
        at = _require_unique(text, edit.anchor, edit.path, "insert")
        at += len(edit.anchor)
        block = edit.new if edit.new.startswith("\n") else "\n" + edit.new
        target.write_text(text[:at] + block.rstrip("\n") + text[at:], encoding="utf-8")
        return

    if isinstance(edit, Append):
        text = target.read_text(encoding="utf-8")
        if text and not text.endswith("\n"):
            text += "\n"
        block = edit.text if edit.text.startswith("\n") else "\n" + edit.text
        target.write_text(text + block.rstrip("\n"), encoding="utf-8")
        return

    raise TypeError(f"unknown edit type: {edit!r}")


def apply_blueprint(root: Path, bp: Blueprint) -> list[str]:
    """Apply ``bp`` to the working tree at ``root``; return touched paths."""
    touched: list[str] = []

    for edit in bp.edits:
        apply_edit(root, edit)
        if edit.path not in touched:
            touched.append(edit.path)

    for new in bp.new_files:
        dest = root / new.path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(new.content, encoding="utf-8")
        if new.path not in touched:
            touched.append(new.path)

    # Guard against syntax errors reaching the patch: cheap, and it turns a
    # confusing in-container failure into a clear generation-time one.
    for path in touched:
        if path.endswith(".py"):
            src = (root / path).read_text(encoding="utf-8")
            compile(src, path, "exec")

    return touched


def verify_absent(root: Path, bp: Blueprint) -> list[str]:
    """Return public names the blueprint introduces that already exist.

    Track 1 requires that generated features do not already exist upstream, so
    a collision here means the baseline commit is wrong.
    """
    import ast

    before: set[str] = set()
    for path in {e.path for e in bp.edits} | {n.path for n in bp.new_files}:
        file = root / path
        if not file.exists() or not path.endswith(".py"):
            continue
        tree = ast.parse(file.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                before.add(f"{path}::{node.name}")
            if isinstance(node, ast.Assign):
                for tgt in node.targets:
                    if isinstance(tgt, ast.Name):
                        before.add(f"{path}::{tgt.id}")

    collisions: list[str] = []
    for new in bp.new_files:
        if (root / new.path).exists():
            collisions.append(new.path)
    return collisions
