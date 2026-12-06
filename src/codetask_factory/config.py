"""Repository and environment configuration for the task factory.

Everything that is specific to *which* repository the factory targets lives
here, so switching the factory to ``zod`` or ``jsoncpp`` is a matter of
supplying a different ``RepoConfig`` plus a set of blueprints written against
that repository's language.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class RepoConfig:
    """Description of the starting repository and how to test it."""

    slug: str
    url: str
    language: str
    ref: str
    base_commit: str
    license_id: str
    license_text: str
    package_root: str
    test_dir: str
    test_command: list[str]
    docker_base_image: str
    python_pkg: str = "click"
    # The subdirectory placed on PYTHONPATH so the checkout's sources are the
    # importable package (click is src-layout, so this is "src").
    pythonpath: str = "src"
    keywords: list[str] = field(default_factory=list)


CLICK = RepoConfig(
    slug="pallets/click",
    url="https://github.com/pallets/click",
    language="python",
    ref="8.1.8",
    base_commit="934813e4d421071a1b3db3973c02fe2721359a6e",
    license_id="BSD-3-Clause",
    license_text="BSD-3-Clause (Pallets contributors)",
    package_root="src/click",
    test_dir="tests",
    test_command=["python", "-m", "pytest", "-p", "no:cacheprovider", "-q"],
    # The container is built on the Python version click 8.1.8 targeted, and the
    # test runner is pinned to the release its own CI used, so the in-container
    # baseline is exactly what the upstream authors validated. (A newer pytest
    # would trip click's ``filterwarnings = ["error"]`` on its own tests.)
    docker_base_image="python:3.12-slim",
    python_pkg="click",
    keywords=["click", "cli", "python", "feature-development", "harbor"],
)


@dataclass(frozen=True)
class HarborConfig:
    """Tunables for the generated Harbor task packages."""

    org: str = "innodata"
    version: str = "1.0.0"
    agent_timeout_sec: float = 900.0
    verifier_timeout_sec: float = 900.0
    build_timeout_sec: float = 1800.0
    cpus: int = 2
    memory_mb: int = 4096
    # Match the test runner click 8.1.8's own CI pins (requirements/tests.txt),
    # so the container baseline is exactly what the upstream authors validated.
    # The container is built on Python 3.12, the era this release targeted.
    python_version: str = "3.12"
    pytest_version: str = "8.3.4"


HARBOR = HarborConfig()
