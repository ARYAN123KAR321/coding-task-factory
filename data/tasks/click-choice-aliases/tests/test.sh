#!/bin/bash
# Harbor verifier entry point. In shared mode it runs in the same container
# the agent (or the oracle) worked in, so the repository under /app reflects
# whatever state that pass left it in. Two independent checks drive the reward:
#
#   1. Feature tests  (/tests/test_outputs.py): pass only once the feature is
#      present. Absent -> reward 0.
#   2. Regression tests (/app/tests, the repository's own existing suite): must
#      keep passing. A broken baseline -> reward 0.
#
# The patched package is imported from /app via the editable install, so both
# suites observe the exact code under test.
set -uo pipefail

reward=1.0

mkdir -p /logs/verifier
cd /app

# --- feature tests (fail_to_pass) -------------------------------------
if ! python -m pytest /tests/test_outputs.py -p no:cacheprovider -rA \
    > /logs/verifier/feature.txt 2>&1; then
  reward=0.0
fi

# --- existing regression tests (pass_to_pass) --------------------------
if ! python -m pytest /app/tests -p no:cacheprovider -q \
    > /logs/verifier/regression.txt 2>&1; then
  reward=0.0
fi

echo "$reward" > /logs/verifier/reward.txt
echo "reward: $reward"
