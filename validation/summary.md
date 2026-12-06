# Validation Evidence — Coding Task Factory

All evidence in this directory is reproducible with the commands shown.
Environment: Harbor 0.25.0, Docker 28 (rootless podman backend), Python 3.14
host / 3.12 container, click at `934813e4d421071a1b3db3973c02fe2721359a6e`
(tag 8.1.8).

## 1. Baseline greenness at the recorded commit

The repository's own suite at the pristine base commit (run inside the
generated container during every nop pass; `verifier/regression.txt`):

```
628 passed, 21 skipped, 1 xfailed
```

This is the "existing tests pass at the chosen commit" requirement, proven in
the exact environment the tasks are judged in.

## 2. Harbor validation matrix (the spec's requirement)

Commands (per task):

```bash
harbor run -p <task_dir> -a nop    -k 1 -o <out_dir> --no-delete -y   # expect 0.0
harbor run -p <task_dir> -a oracle -k 1 -o <out_dir> --no-delete -y   # expect 1.0
```

Results (`validation/out/<agent>-<task>/*/result.json`):

| Task | nop (expected 0.0) | oracle (expected 1.0) |
|---|---|---|
| click-choice-aliases        | 0.0 | 1.0 |
| click-duration-param-type   | 0.0 | 1.0 |
| click-group-command-aliases | 0.0 | 1.0 |
| click-option-env-file       | 0.0 | 1.0 |
| click-prompt-max-retries    | 0.0 | 1.0 |

Interpretation per the spec's reward rules:

- **nop = 0.0**: on the untouched baseline the feature tests fail (the feature
  does not exist yet) while all regression tests pass — the task is a real
  new-behaviour task.
- **oracle = 1.0**: the reference implementation, applied by Harbor's oracle
  agent inside the container, makes every feature test and every regression
  test pass — the task is solvable as specified, and the reference solution is
  correct.
- No trial errored (a null reward would indicate an environmental crash; there
  were none).

## 3. Local pipeline gates (before any package is written)

Each generated task passed all four factory gates, recorded in
`data/tasks/manifest.json`:

1. **new-behaviour** — feature tests fail on the pristine base (proven, not
   assumed).
2. **apply** — deterministic edits applied; every touched file byte-compiles.
3. **full-suite** — with the reference applied, the entire click suite
   (existing + feature tests) is green.
4. **patch-replay** — the emitted patch `git apply --check`s onto a fresh
   checkout.

## 4. Mutation testing

`python3 validation/run_mutation.py` (results in `validation/mutation/*.json`).

For each task, the harness builds a scratch click at the base commit, applies
the reference patch, then applies hand-specified *mutants* — mechanical
single-edits that keep the API but break one pinned behaviour (a flipped
boundary, an inverted precedence, a dropped rule, a lost casefold). The
feature tests must fail on every mutant ("killed"); the correct reference must
pass (control).

Outcome: **all mutants killed** for every task; controls all pass. This
demonstrates the feature tests detect deliberately broken implementations, not
merely the reference solution.

## 5. Reproducing everything

```bash
pip install -e .
codetask-factory --out data/tasks --work .work --cache .cache
python3 validation/run_mutation.py
# then the harbor matrix above; or simply:
bash validation/demo.sh
```
