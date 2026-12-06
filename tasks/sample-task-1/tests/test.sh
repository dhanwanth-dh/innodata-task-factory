#!/bin/bash

REWARD_FILE="/logs/verifier/reward.txt"
mkdir -p /logs/verifier

TESTS_DIR="/tests"
CLICK_DIR="/app/click"

cd "$CLICK_DIR"

# Read test node IDs from JSON (array of strings)
FTP=$(python3 -c "
import json
ids = json.load(open('$TESTS_DIR/fail_to_pass.json'))
# Prefix bare filenames with TESTS_DIR so pytest can find them
resolved = []
for i in ids:
    if i.startswith('/') or '/' in i.split('::')[0]:
        resolved.append(i)
    else:
        resolved.append('$TESTS_DIR/' + i)
print('\n'.join(resolved))
")

PTP=$(python3 -c "
import json
ids = json.load(open('$TESTS_DIR/pass_to_pass.json'))
resolved = []
for i in ids:
    if i.startswith('/') or '/' in i.split('::')[0]:
        resolved.append(i)
    else:
        resolved.append(i)
print('\n'.join(resolved))
")

ALL_PASS=1

# Run fail_to_pass tests (must now pass after the fix)
if [ -n "$FTP" ]; then
    echo "=== fail_to_pass tests ==="
    echo "$FTP" | xargs python3 -m pytest -x -q -W ignore::pytest.PytestRemovedIn10Warning 2>&1 || ALL_PASS=0
fi

# Run pass_to_pass tests (must still pass)
if [ -n "$PTP" ]; then
    echo "=== pass_to_pass tests ==="
    echo "$PTP" | xargs python3 -m pytest -x -q -W ignore::pytest.PytestRemovedIn10Warning 2>&1 || ALL_PASS=0
fi

if [ "$ALL_PASS" -eq 1 ]; then
    echo "1.0" > "$REWARD_FILE"
else
    echo "0.0" > "$REWARD_FILE"
fi
