"""Blueprint data model: the declarative description of one generated task.

A blueprint is *not* a hand-written patch. It is a structured, machine-checkable
description of a feature: where in the repository it hooks in, the exact
deterministic source edits that implement it, the tests that pin its
behaviour, and the requirement prose shown to the evaluated agent. The factory
turns blueprints into patch + task package, so the pipeline -- not a person --
produces the deliverable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal


@dataclass(frozen=True)
class Replace:
    """Replace the exact span between two unique anchors.

    ``start`` and ``end`` are literal substrings of the target file. The
    replaced span begins at ``start`` and ends at the end of ``end``; both
    anchors must occur exactly once in the file, otherwise the blueprint fails
    loudly rather than emitting a wrong patch.
    """

    path: str
    start: str
    end: str
    new: str
    kind: Literal["replace"] = "replace"


@dataclass(frozen=True)
class InsertAfter:
    """Insert ``new`` immediately after the unique anchor ``anchor``."""

    path: str
    anchor: str
    new: str
    kind: Literal["insert_after"] = "insert_after"


@dataclass(frozen=True)
class Append:
    """Append ``text`` to the end of a file."""

    path: str
    text: str
    kind: Literal["append"] = "append"


Edit = Replace | InsertAfter | Append


@dataclass(frozen=True)
class NewFile:
    """A file created entirely by the reference implementation."""

    path: str
    content: str


@dataclass(frozen=True)
class Blueprint:
    """One feature-development task, fully specified.

    Attributes
    ----------
    key:
        Stable identifier; becomes the task directory name.
    title:
        Short imperative summary, used in the task description.
    motivation:
        Why a real CLI author wants this. Shown to the agent.
    spec:
        The precise, testable behavioural contract. Each bullet is a rule the
        feature tests assert. This is the substance of ``instruction.md``.
    notes:
        Optional clarifications/edge cases for the agent.
    edits:
        Ordered deterministic source edits forming the reference solution.
    new_files:
        Files the solution adds wholesale.
    feature_tests:
        pytest source asserting the new behaviour (``fail_to_pass``).
    p2p_tests:
        Existing test files whose tests must keep passing (``pass_to_pass``).
    difficulty / tags / category:
        Metadata written into ``task.toml``.
    expert_time_min / junior_time_min:
        Effort estimates for ``task.toml``.
    """

    key: str
    title: str
    motivation: str
    spec: list[str]
    notes: list[str]
    edits: list[Edit]
    new_files: list[NewFile]
    feature_tests: str
    p2p_tests: list[str]
    difficulty: str = "medium"
    category: str = "feature_development"
    tags: list[str] = field(default_factory=list)
    expert_time_min: float = 20.0
    junior_time_min: float = 60.0
    # Behavioural axis this task varies along, for the novelty report.
    variation_axis: str = ""
