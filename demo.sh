#!/usr/bin/env bash
# demo.sh — Single-task demo for innodata-task-factory.
# Uses the pre-validated task-2 (click.styled_error) from generated_tasks/task-2.
# Does NOT require a GEMINI_API_KEY.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")" && pwd)"
VENV="$REPO_ROOT/.venv/bin"
TASK_DIR="$REPO_ROOT/generated_tasks/task-2"
LOGS_DIR="$REPO_ROOT/logs/demo"

# ── Colours ──────────────────────────────────────────────────────────────────
RED='\033[0;31m'; GREEN='\033[0;32m'; CYAN='\033[0;36m'; BOLD='\033[1m'; NC='\033[0m'

step()  { echo -e "\n${CYAN}${BOLD}==> $*${NC}"; }
ok()    { echo -e "${GREEN}[PASS]${NC} $*"; }
fail()  { echo -e "${RED}[FAIL]${NC} $*"; exit 1; }

# ── Preflight ─────────────────────────────────────────────────────────────────
step "Preflight checks"

[ -f "$VENV/harbor" ]  || fail "harbor not found — run: python3 -m venv .venv && .venv/bin/pip install 'harbor==0.25.*'"
[ -f "$VENV/python3" ] || fail ".venv/bin/python3 not found"
docker info > /dev/null 2>&1 || fail "Docker is not running"
[ -d "$TASK_DIR" ]     || fail "Task directory not found: $TASK_DIR — run dry_run.py first"
[ -f "$TASK_DIR/task.toml" ] || fail "task.toml missing in $TASK_DIR"

ok "harbor, Python, Docker, and task directory all present"

# ── Show task summary ─────────────────────────────────────────────────────────
step "Task: task-2 (error formatting — click.styled_error)"
echo ""
echo "  instruction.md:"
sed 's/^/    /' "$TASK_DIR/instruction.md" | head -20
echo ""
echo "  solution/solve.sh:"
sed 's/^/    /' "$TASK_DIR/solution/solve.sh"
echo ""
echo "  tests/fail_to_pass.json:"
sed 's/^/    /' "$TASK_DIR/tests/fail_to_pass.json"

# ── nop agent (expect reward 0.0) ─────────────────────────────────────────────
step "Running harbor run --agent nop (expect reward 0.0)"
mkdir -p "$LOGS_DIR/nop"

"$VENV/harbor" run \
    -p "$TASK_DIR" \
    -a nop \
    -k 1 \
    -o "$LOGS_DIR/nop" \
    -y 2>&1 | tee /tmp/demo_nop.log

NOP_REWARD=$(python3 -c "
import re, sys
txt = open('/tmp/demo_nop.log').read()
in_rt = False
for line in txt.splitlines():
    if 'Reward' in line and 'Count' in line:
        in_rt = True
        continue
    if in_rt:
        m = re.search(r'[|\u2502]\s*([\d.]+)\s*[|\u2502]', line)
        if m:
            print(m.group(1))
            sys.exit(0)
m = re.search(r'Mean:\s*([\d.]+)', txt)
print(m.group(1) if m else 'unknown')
")

echo ""
if python3 -c "import sys; sys.exit(0 if float('$NOP_REWARD') == 0.0 else 1)" 2>/dev/null; then
    ok "nop reward = $NOP_REWARD (correct: unpatched click fails the tests)"
else
    fail "nop reward = $NOP_REWARD (expected 0.0)"
fi

# ── oracle agent (expect reward 1.0) ──────────────────────────────────────────
step "Running harbor run --agent oracle (expect reward 1.0)"
mkdir -p "$LOGS_DIR/oracle"

"$VENV/harbor" run \
    -p "$TASK_DIR" \
    -a oracle \
    -k 1 \
    -o "$LOGS_DIR/oracle" \
    -y 2>&1 | tee /tmp/demo_oracle.log

ORACLE_REWARD=$(python3 -c "
import re, sys
txt = open('/tmp/demo_oracle.log').read()
in_rt = False
for line in txt.splitlines():
    if 'Reward' in line and 'Count' in line:
        in_rt = True
        continue
    if in_rt:
        m = re.search(r'[|\u2502]\s*([\d.]+)\s*[|\u2502]', line)
        if m:
            print(m.group(1))
            sys.exit(0)
m = re.search(r'Mean:\s*([\d.]+)', txt)
print(m.group(1) if m else 'unknown')
")

echo ""
if python3 -c "import sys; sys.exit(0 if float('$ORACLE_REWARD') == 1.0 else 1)" 2>/dev/null; then
    ok "oracle reward = $ORACLE_REWARD (correct: reference solution passes all tests)"
else
    fail "oracle reward = $ORACLE_REWARD (expected 1.0)"
fi

# ── Summary ───────────────────────────────────────────────────────────────────
step "Demo complete"
echo ""
echo -e "  ${BOLD}Task:${NC}          task-2 — click.styled_error()"
echo -e "  ${BOLD}nop reward:${NC}    $NOP_REWARD  (unpatched click, tests fail)"
echo -e "  ${BOLD}oracle reward:${NC} $ORACLE_REWARD  (reference solution applied, tests pass)"
echo -e "  ${BOLD}Logs:${NC}          $LOGS_DIR"
echo ""
echo "  To run all 5 tasks with Gemini generation:"
echo "    export GEMINI_API_KEY=your-key"
echo "    source .venv/bin/activate && python3 factory.py"
echo ""
echo "  To run all 5 tasks without Gemini (hardcoded patches):"
echo "    source .venv/bin/activate && python3 dry_run.py"
echo ""
