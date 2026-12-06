# Coding Task Factory — Innodata AI Hackathon (Track 1)

An automated pipeline that reads the [pallets/click](https://github.com/pallets/click)
repository at a pinned baseline commit and generates **five containerized,
Harbor-compatible feature-development task packages** — no hand-crafted tasks, no
manual patch editing. Everything a judge runs is produced by `codetask-factory`.

## What it produces

```
data/tasks/
├── manifest.json                     # per-task generation evidence
├── click-duration-param-type/        # new Duration type (type conversion axis)
├── click-option-env-file/            # env_file fallback for options (precedence axis)
├── click-choice-aliases/             # Choice aliases (matching-semantics axis)
├── click-group-command-aliases/      # Group subcommand aliases (dispatch axis)
└── click-prompt-max-retries/         # bounded prompt retries (error-handling axis)
```

Each package is a standard Harbor task directory:

```
<task>/
├── instruction.md          # the only file the evaluated agent sees
├── task.toml               # metadata: repo, base_commit, licensing, difficulty
├── environment/Dockerfile  # click @ base_commit + pinned pytest, non-root user
├── solution/solve.sh       # reference implementation (applies a generated patch)
└── tests/
    ├── test.sh             # verifier entry point; writes /logs/verifier/reward.txt
    ├── test_outputs.py     # feature tests (fail_to_pass)
    ├── fail_to_pass.json   # SWE-bench-style lists
    └── pass_to_pass.json
```

## Requirements

- Python ≥ 3.11 with a virtualenv
- Docker running (Harbor builds and executes in containers)
- `pip install "harbor==0.25.*"` (verified with 0.25.0)
- Network access to PyPI and github.com for the first build

## Quick start

```bash
# 1. create/activate a venv and install the factory
python3 -m venv .venv && source .venv/bin/activate
pip install -e .

# 2. generate the five task packages (clones click once, then works offline)
codetask-factory --out data/tasks --work .work --cache .cache

# 3. validate the full matrix with Harbor (oracle must reward 1.0, nop 0.0)
for task in data/tasks/click-*; do
  harbor run -p "$task" -a nop    -k 1 -o "validation/out/nop-$(basename $task)"    --no-delete -y
  harbor run -p "$task" -a oracle -k 1 -o "validation/out/oracle-$(basename $task)" --no-delete -y
done
```

`codetask-factory` is deterministic and repeatable: same repository commit,
same blueprints, same packages. It never mutates the source repository — every
blueprint edits a throwaway `git worktree` and the reference patch is a plain
`git diff` against the recorded base commit.

## How the factory works (four gates per task)

1. **Acquire** — clone `pallets/click` once into `.cache/repo.git`; verify the
   pinned `8.1.8` ref still resolves to the recorded 40-char commit
   (`934813e4d421071a1b3db3973c02fe2721359a6e`).
2. **New-behaviour gate** — apply the blueprint's *feature tests* to a pristine
   worktree and run the repository's suite. The tests **must fail** at the base
   commit; if they pass, the "feature" is not new and generation aborts.
3. **Apply + green gate** — apply the blueprint's deterministic, anchor-based
   source edits (any ambiguous anchor aborts rather than guessing), then run the
   **full** suite (628+ existing tests plus the feature tests). Everything must
   pass with the reference implementation in place.
4. **Patch replay gate** — confirm the produced `git diff` applies cleanly to
   another pristine checkout, then package.

Only tasks that clear all gates are written to `data/tasks/`, together with a
`manifest.json` recording patch size, touched files, and per-stage outcomes.

## Task variation strategy

Each blueprint varies along a different behavioural axis of the library —
not rewording:

| Task | Axis | What changes |
|---|---|---|
| `click-duration-param-type` | new type conversion | A `Duration` ParamType that parses `1h30m`-style spans and formats canonically |
| `click-option-env-file` | value-source precedence | Options may load a fallback from a dotenv file; CLI > env > file > default |
| `click-choice-aliases` | matching semantics | `Choice` accepts alias spellings but always returns the canonical value |
| `click-group-command-aliases` | command dispatch | `Group` resolves alias names to canonical subcommands, hidden from help |
| `click-prompt-max-retries` | interactive error policy | `click.prompt` can abort after N invalid inputs instead of looping forever |

## Validation

See `validation/` for Harbor run logs (nop vs oracle per task) and
`docs/TECHNICAL_EXPLANATION.md` for design decisions, assumptions, and the
mutation-testing evidence that the feature tests actually detect broken
implementations.
