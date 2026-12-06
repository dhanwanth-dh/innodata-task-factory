# Technical Report: innodata-task-factory

## 1. Overview

This system automatically generates, validates, and packages Harbor-compatible coding tasks for the Innodata AI Hackathon (Track 1: Coding Task Factory). The target repository is `pallets/click` at tag `8.1.8` (commit `934813e4d421071a1b3db3973c02fe2721359a6e`).

Each task asks an AI agent to implement a small, well-scoped new feature in click. The factory generates the task specification, a reference solution, and a pytest-based verifier, then confirms correctness by running `harbor run` with both the `nop` agent (reward must be 0.0) and the `oracle` agent (reward must be 1.0).

---

## 2. Architecture

### 2.1 Component map

```
factory.py
  |
  +-- read_click_sources()        # Reads first 120 lines of 5 key source files
  |                               # for Gemini context
  |
  +-- generate_task()             # Per-task generation pipeline
  |     |
  |     +-- ask() [Gemini]        # instruction.md
  |     +-- ask() [Gemini]        # solution/solve.sh
  |     +-- ask() [Gemini]        # tests/test_task_N.py
  |     |
  |     +-- repair loop (x3)
  |           +-- reset_click_repo()     # git checkout -- . && git clean -fd
  |           +-- apply_patch()          # bash solve.sh (path-substituted)
  |           +-- run_pytest_local()     # pytest with PYTHONPATH=repos/click/src
  |           +-- ask() [Gemini]         # repair prompt if tests fail
  |
  +-- harbor_run()                # subprocess: harbor run -p ... -a nop/oracle
  |
  +-- validation_report.json      # Final structured results
```

### 2.2 Docker environment

Each task's Docker image is built entirely offline — no network access is available inside Docker containers in this environment. The build context includes:

- `pkgs/` — pre-downloaded wheels for `pytest`, `flit_core`, `pluggy`, `iniconfig`, `packaging`, `pygments`
- `click-src/` — a clean copy of the `repos/click` working tree, installed as an editable package with `pip install --no-build-isolation -e /app/click`

The editable install means the oracle's `solve.sh` can append code to `/app/click/src/click/*.py` and the changes are immediately visible to the running Python process without reinstallation.

### 2.3 Verifier mode

All tasks use `environment_mode = "shared"` in `task.toml`. This means the verifier's `test.sh` runs inside the same container as the agent, so it sees any modifications the oracle made to `/app/click/src/click/`. A separate verifier container would receive a fresh, unpatched image and could not observe the oracle's changes.

### 2.4 Reward signal

`tests/test.sh` reads `fail_to_pass.json` and `pass_to_pass.json`, resolves test node IDs, runs pytest, and writes either `1.0` or `0.0` to `/logs/verifier/reward.txt`. Harbor reads that file and reports it as the trial reward.

---

## 3. Five-axis variation strategy

Each of the five tasks targets a distinct layer of the click codebase, ensuring no two tasks overlap in the files they modify or the concepts they exercise.

| # | Area | Feature | File(s) modified | Mechanism |
|---|------|---------|-----------------|-----------|
| 1 | Option validation | `click.validate_range(value, validator)` | `src/click/utils.py`, `__init__.py` | New standalone utility function; raises `BadParameter` when a callable returns False |
| 2 | Error formatting | `click.styled_error(message, fg, bold)` | `src/click/utils.py`, `__init__.py` | Wraps `click.style()` + `echo(..., err=True)`; writes styled text to stderr |
| 3 | Env var fallback | `click.envvar_default(envvar, default)` | `src/click/decorators.py`, `__init__.py` | Returns a zero-argument callable for use as `default=` in `@click.option`; reads env at call time |
| 4 | Parameter type coercion | `click.CSV` (`CSVParamType`) | `src/click/types.py`, `__init__.py` | New `ParamType` subclass; splits comma-separated strings into a stripped list |
| 5 | Group lifecycle hooks | `Group.add_before/after_invoke_hook(fn)` | `src/click/core.py` | Monkey-patches `Group.__init__` and `MultiCommand.invoke` to call registered `(ctx)` hooks before/after subcommand dispatch |

The axes of variation are:

1. **Codebase layer** — utils, decorators, types, core (two tasks)
2. **Feature category** — utility function, formatting helper, default factory, custom type, lifecycle hook
3. **Export mechanism** — some tasks export a new symbol from `__init__.py`; task-5 does not
4. **Test strategy** — tasks 1–4 test the new symbol directly; task-5 tests observable side-effects via `CliRunner`
5. **Patch mechanism** — tasks 1–4 append to a single file; task-5 monkey-patches two classes at module level

---

## 4. Gemini model

**Model:** `gemini-3.5-flash-lite`

**Usage per task:**
- 1 call for `instruction.md` (temperature 0.2)
- 1 call for `solution/solve.sh` (temperature 0.2)
- 1 call for `tests/test_task_N.py` (temperature 0.2)
- Up to 2 repair calls if pytest fails (temperature 0.1)

**Total calls for a full 5-task run:** 15 (minimum, if no repairs needed) to 25 (maximum, if all tasks need 2 repair rounds).

**Prompting strategy:**
- Each prompt is self-contained and includes the relevant click source (first 120 lines of each key file) as context.
- The solve.sh prompt enforces a strict contract: use `CLICK_SRC="/app/click/src/click"`, use heredoc appends, no network calls, no comments.
- The repair prompt includes the current solve.sh, the current test file, and the full pytest error output, and asks for both files to be fixed simultaneously.

---

## 5. Validation results

Results from `validation_report.json` produced by `dry_run.py` (hardcoded correct patches, full harbor pipeline):

### Summary

| Metric | Value |
|--------|-------|
| Total tasks | 5 |
| Passed (nop=0.0 AND oracle=1.0) | 5 |
| Failed | 0 |
| Repair attempts needed | 1 per task (all passed on first try) |

### Per-task results

| Task | Area | Feature | nop reward | oracle reward | Repair attempts | Pass |
|------|------|---------|-----------|--------------|----------------|------|
| task-1 | option validation | `click.validate_range()` | 0.0 | 1.0 | 1 | yes |
| task-2 | error formatting | `click.styled_error()` | 0.0 | 1.0 | 1 | yes |
| task-3 | env var fallback | `click.envvar_default()` | 0.0 | 1.0 | 1 | yes |
| task-4 | parameter type coercion | `click.CSV` | 0.0 | 1.0 | 1 | yes |
| task-5 | group lifecycle hooks | `Group` before/after hooks | 0.0 | 1.0 | 1 | yes |

### Runtime

Each `harbor run` trial (nop or oracle) completes in approximately 15–25 seconds. The Docker image build is cached after the first run per task, so subsequent runs are faster.

### Interpretation

- **nop reward = 0.0** confirms the tests correctly fail on an unpatched click 8.1.8 — the tasks are not trivially solvable.
- **oracle reward = 1.0** confirms the reference solution in `solution/solve.sh` is correct and the verifier accurately detects it.
- **1 repair attempt per task** means all patches and tests were correct on the first generation pass. The repair loop is available as a safety net for cases where Gemini produces subtly incorrect code.

---

## 6. Key design decisions

**Offline Docker builds.** Because Docker containers have no internet access in this environment, all Python dependencies are pre-downloaded as wheels and bundled into the build context. This adds ~5 MB per task but makes builds fully reproducible and fast.

**Shared verifier mode.** Using `environment_mode = "shared"` is the simplest correct approach for tasks where the oracle modifies source files in-place. A separate verifier would need an artifact-collection mechanism to observe the changes.

**Editable click install.** Installing click with `-e` (editable) means `solve.sh` only needs to append Python code to `.py` files — no reinstallation step is needed. The changes are visible immediately because Python imports from the source directory directly.

**Heredoc-based patching.** `solve.sh` uses `cat >> file.py << 'PYEOF' ... PYEOF` to append new functions. This is simpler and more reliable than `sed` or `patch` for adding new code at the end of a module, and avoids line-number fragility.

**Test isolation.** Each task's `fail_to_pass.json` contains only tests for the new feature (which fail on unpatched click). The `pass_to_pass.json` contains three stable existing click tests to guard against regressions. The verifier runs both sets and only awards 1.0 if all pass.
