#!/usr/bin/env bash
# Walkthrough demo: the full pipeline operating end-to-end.
#
# This is the script the walkthrough video follows. Each stage prints what it
# is doing and shows real evidence (file listings, test output, rewards).
#
# Usage:  bash validation/demo.sh
set -euo pipefail

FACTORY="$(cd "$(dirname "$0")/.." && pwd)"
cd "$FACTORY"

step() { printf '\n\033[1;36m== %s\033[0m\n' "$*"; }

step "0. Environment"
python3 --version
pip show codetask-factory 2>/dev/null | head -2 || pip install -e .
harbor --version
docker info --format '{{.ServerVersion}}' | head -1

step "1. Baseline: the repository and its commit"
git -C .cache/repo.git log --oneline -1 934813e4d421071a1b3db3973c02fe2721359a6e 2>/dev/null \
  || echo "(clone happens on first factory run)"
echo "base_commit = 934813e4d421071a1b3db3973c02fe2721359a6e (tag 8.1.8)"

step "2. Generate the five task packages"
codetask-factory --out data/tasks --work .work --cache .cache

step "3. What got produced"
ls -1 data/tasks/
cat data/tasks/manifest.json | python3 -c "
import json,sys
m=json.load(sys.stdin)
for t in m['tasks']:
    print(f\"  {t['blueprint']:34s} patch={t['patch_bytes']:6d}B  files={len(t['touched_files'])}\")
"

step "4. Inside one package"
find data/tasks/click-duration-param-type -maxdepth 2 -not -path '*/environment/repo*' | sort
echo
echo "--- instruction.md (first 25 lines) ---"
head -25 data/tasks/click-duration-param-type/instruction.md

step "5. Prove the feature is new: pristine repo vs solution patch"
echo -n "  'class Duration' in pristine environment repo: "
grep -c "class Duration" data/tasks/click-duration-param-type/environment/repo/src/click/types.py || true
echo -n "  'class Duration' in reference solution patch:  "
grep -c "class Duration" data/tasks/click-duration-param-type/solution/solve.sh || true

step "6. Harbor validation matrix (nop must be 0.0, oracle 1.0)"
mkdir -p validation/out
for a in nop oracle; do
  echo "-- harbor run -a $a --"
  harbor run -p data/tasks/click-duration-param-type -a $a -k 1 \
    -o validation/out/demo-$a --no-delete -y 2>&1 | grep -E "Total runtime|Results written" || true
done
python3 - <<'PY'
import json, pathlib
for a in ("nop", "oracle"):
    d = sorted(pathlib.Path("validation/out").glob(f"demo-{a}/*/result.json"))[-1]
    r = json.loads(d.read_text())
    ev = next(iter(r["stats"]["evals"].values()))
    print(f"  {a:6s} reward:", list(ev["reward_stats"]["reward"]))
PY

step "7. Mutation testing: do the feature tests catch broken code?"
python3 validation/run_mutation.py --tasks-dir data/tasks 2>&1 | tail -8

step "8. Deliverables checklist"
for f in README.md docs/TECHNICAL_EXPLANATION.md data/tasks validation/summary.md; do
  [ -e "$f" ] && echo "  [x] $f" || echo "  [ ] $f (missing)"
done

printf '\nDemo complete.\n'
