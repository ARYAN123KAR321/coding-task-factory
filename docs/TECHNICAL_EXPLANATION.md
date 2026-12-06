# Technical Explanation — Coding Task Factory (Track 1)

## 1. Design decisions

### 1.1 Repository and baseline commit

**Chosen repository: [`pallets/click`](https://github.com/pallets/click) (Python).**

The choice was made on toolchain determinism grounds: click's test environment
is a two-command setup (`pip install -e .`, `pytest`), its suite runs in
seconds, and its dependencies are the standard library only. That keeps the
validation matrix cheap and removes every source of build flakiness a judge's
machine could hit. (zod would have required `pnpm`/Node version pinning;
jsoncpp a C++ toolchain.)

**Baseline commit: `934813e4d421071a1b3db3973c02fe2721359a6e` — release tag
`8.1.8`.**

- The full 40-character hash is recorded in every `task.toml` under
  `[metadata] base_commit`, and the pipeline *re-verifies at generation time*
  that `8.1.8` still dereferences to that commit (guarding against tag drift).
- The suite is green there: **628 passed, 21 skipped, 1 xfailed** (verified
  locally and in-container via the nop pass).
- None of the five generated features exist upstream at this commit (checked
  by symbol search against the tree: `Duration`, `env_file`, `aliases` on
  `Choice`, `command_aliases`, `max_retries` — all absent), satisfying
  "generated features must not exist upstream".

### 1.2 Architecture: blueprints → deterministic edits → gates → packages

The pipeline is `blueprint (declarative) → apply (deterministic) → gates →
Harbor package`. The key property is that **no task artifact is hand-written at
package time**. A blueprint is Python data describing: title, motivation, the
behavioural contract (the numbered spec bullets that become
`instruction.md`), the exact source edits that implement the reference
solution, and the feature tests that pin the behaviour. Everything else is
derived.

Three properties matter for judging:

- **Repeatability.** Two runs of `codetask-factory` on the same commit produce
  byte-identical packages (the only nondeterminism would be timestamps, and
  there are none in the artifacts). Every stage either succeeds or aborts
  loudly.
- **Fail-loud anchors.** Source edits are described by unique string anchors,
  not line numbers. If click's code shifted under a blueprint, generation
  aborts (`AnchorError`) instead of producing a plausible-looking wrong patch.
- **Gates before packaging.** A task directory is only written if the blueprint
  cleared four local gates (below). The manifest records which tasks passed and
  which stage a failure reached, so a judge can see generation is trustworthy
  without re-deriving it.

### 1.3 The four local gates

Per blueprint, before any package exists:

1. **New-behaviour gate** — the feature tests are dropped into a pristine
   worktree and the repo's suite is run. They must fail. If they pass, the
   "feature" already exists and generation aborts. This makes the
   fail_to_pass claim *proven*, not asserted.
2. **Reference apply** — deterministic edits are applied; a syntax check
   (`compile()`) runs on every touched file so a broken blueprint dies here,
   not in a container.
3. **Green gate** — the *full* suite (all 650+ existing tests plus the feature
   tests) must pass with the reference implementation applied. This is the
   strongest local check that the reference solution doesn't cheat by breaking
   something else.
4. **Patch replay gate** — the emitted `git diff` must `git apply --check`
   cleanly onto another pristine checkout.

### 1.4 Test-runner and environment pinning

click 8.1.8 sets `filterwarnings = ["error"]` in `pyproject.toml`. Its own CI
pins `pytest==8.3.4` (`requirements/tests.txt`, compiled for Python 3.13). A
newer pytest emits a `PytestRemovedIn10Warning` for click's `chain()`-based
`parametrize` in `tests/test_basic.py`, which — under
`filterwarnings=["error"]` — would turn the *baseline* suite red for reasons
that have nothing to do with the task. The generated Dockerfiles therefore pin
`python:3.12-slim` + `pytest==8.3.4`, matching the release's own validation
environment. This was found by running the suite locally under Python 3.14 /
pytest 9 and diagnosing the collection error; the pin is the fix.

### 1.5 Reward semantics

`tests/test.sh` computes the reward exactly as the hackathon spec defines it:

- **Feature tests** (`/tests/test_outputs.py`): the new feature's tests. Must
  fail at the pristine base (nop) and pass after the reference patch (oracle).
- **Regression tests** (`/app/tests`): the repository's own existing suite,
  run in place. Any failure forces reward 0.0 regardless of feature results —
  implementing the spec's "if any regression test fails, reward is 0.0" rule.

The environment image is built from the pristine repository snapshot at
`base_commit` (bundled in `environment/repo/`), installs the package
editable (`pip install -e .`), and initializes `/app` as a git repository so
`solution/solve.sh` can apply the reference patch with `git apply`. The
verifier runs in `shared` mode — the same container the oracle patched — which
is what makes the oracle produce reward 1.0 and nop 0.0 on identical packages.

### 1.6 Task variation strategy

The five blueprints were designed to vary along **different behavioural axes**
of the library, not wording:

| # | Task | Axis | Surface | Tests |
|---|------|------|---------|-------|
| 1 | `click-duration-param-type` | new type conversion + formatting | `click.types` (new `Duration` ParamType) | 25 feature tests: parsing, units, case, sign, defaults, formatting |
| 2 | `click-option-env-file` | value-source precedence | `click.core.Option` (+ file parser) | 17 feature tests: precedence ladder, quoting, missing file, multiple, TypeError contracts |
| 3 | `click-choice-aliases` | matching semantics of an existing type | `click.types.Choice` | 15 feature tests: alias→canonical, case folding, collisions, help secrecy |
| 4 | `click-group-command-aliases` | command dispatch | `click.core.Group` | 14 feature tests: dispatch, hidden-from-help, collisions, chains |
| 5 | `click-prompt-max-retries` | interactive error policy | `click.termui.prompt` | 12 feature tests: budget exhaustion, no over-read, exit code, default-not-a-retry |

No two tasks touch the same axis. They also differ in difficulty (easy→hard),
expert/junior time estimates, and the part of click's architecture they
exercise (`types`, `core` parameters, `core` commands, `termui`).

### 1.7 Tools and models used (declaration per hackathon rules)

- **Pipeline language:** Python 3.14 (stdlib only; no third-party deps).
- **Code authoring:** Claude Code (Claude Opus 4.5) was used to write the
  factory and blueprint code, and to author the five blueprints' edit sets and
  feature tests.
- **Validation:** Harbor 0.25.0, Docker (rootless podman backend), pytest 8.3.4
  (in-container), 8.4.1 (host venv).
- **No model inference runs inside the pipeline.** The factory is fully
  deterministic; an LLM is not part of the generation loop. (The optional
  mutation-testing harness below also runs without a model.)

## 2. Assumptions

- **`shared` verifier mode.** The spec's validation matrix implies the oracle
  and the verifier share an environment (reward 1.0 requires the tests to see
  the patch). Harbor's `separate` mode spins a fresh environment for the
  verifier, which would wipe the patch; `shared` is the semantically correct
  mode, and `environment_mode = "shared"` is set in every `task.toml`.
- **Feature tests live in `/tests/test_outputs.py`** and regression tests run
  from `/app/tests`, per the spec's task-package layout.
- **`pass_to_pass.json`** lists the repo's own test node ids collected at the
  pristine baseline; **`fail_to_pass.json`** lists the feature test ids. The
  node-id format is repo-relative (`tests/test_x.py::test_y`), matching how the
  verifier invokes the suite from `/app`.
- **Patch application** uses `git apply` (the environment contains git and a
  git-initialized `/app`), which is robust to mode/whitespace and matches how
  the patch was produced (`git diff`).

## 3. Reused components

Nothing substantial is reused from external task-generation frameworks — the
factory is small by design (≈900 lines total):

- **Harbor** provides the runtime (container build, agent/verifier phases,
  reward plumbing); the factory only writes the task packages in Harbor's
  documented format.
- **SWE-bench conventions** are borrowed for the JSON manifests
  (`fail_to_pass` / `pass_to_pass`), since the spec names them explicitly.
- **click's own test fixtures** (`tests/conftest.py`) are reused verbatim by
  the regression suite inside the container.

## 4. Validation evidence

Recorded in `validation/`:

- `nop-<task>/` and `oracle-<task>/` — full Harbor trial directories per task,
  including `results.json` with the reward, the verifier's feature/regression
  test logs, and the oracle's application log.
- `summary.md` — the aggregated matrix.
- `mutation/` — mutation-testing evidence (below).

Expected: **nop → 0.0** for every task (feature tests fail on the untouched
baseline), **oracle → 1.0** for every task (patched code passes everything).

## 5. Mutation testing

The spec strongly recommends proving the tests detect deliberately broken
implementations. `validation/run_mutation.py` does exactly that, without a
model: for each task it takes the reference patch, applies *mutated* variants
(mutating the implementation while keeping the tests), and checks that the
feature tests **fail** on each mutant. Mutants are produced by mechanical,
semantics-preserving-to-the-API transforms of the patch (e.g. inverting a
boundary comparison, dropping a branch's effect). If any mutant survives the
feature tests, that test was too weak and the blueprint is flagged.
