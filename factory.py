"""
factory.py — Innodata AI Hackathon Task Factory
Generates 5 Harbor tasks for pallets/click using the google-genai SDK,
then validates them with harbor run (nop + oracle).
"""

import json
import os
import re
import shutil
import subprocess
import textwrap
import time
from pathlib import Path

from google import genai
from google.genai import types as gtypes

# ── Config ────────────────────────────────────────────────────────────────────
_HERE        = Path(__file__).parent.resolve()
REPO_DIR     = _HERE / "repos" / "click"
CLICK_SRC    = REPO_DIR / "src" / "click"
TEMPLATE_DIR = _HERE / "tasks" / "sample-task-1"
OUT_DIR      = _HERE / "generated_tasks"
LOGS_DIR     = _HERE / "logs"
VENV_PYTHON  = _HERE / ".venv" / "bin" / "python3"
VENV_HARBOR  = _HERE / ".venv" / "bin" / "harbor"
REPORT_PATH  = _HERE / "validation_report.json"
MAX_REPAIR        = 3
GEMINI_MODEL      = "gemini-2.5-flash"
GEMINI_FALLBACK   = "gemini-2.5-flash-lite"
_RATE_RETRIES     = 4
_RATE_BACKOFF_SEC = 15

# ── Task definitions ──────────────────────────────────────────────────────────
TASKS = [
    {
        "slug": "task-1",
        "area": "option validation",
        "name": "innodata/click-option-range-validator",
        "short": "Add click.validate_range() utility",
        "hint": (
            "Add a `validate_range(value, validator, ctx=None, param=None)` "
            "function to `src/click/utils.py`. It calls `validator(value)` and "
            "raises `click.BadParameter` with a descriptive message if the "
            "validator returns False. Returns `value` unchanged on success. "
            "Export it from `src/click/__init__.py`."
        ),
    },
    {
        "slug": "task-2",
        "area": "error formatting",
        "name": "innodata/click-styled-error",
        "short": "Add click.styled_error() helper",
        "hint": (
            "Add a `styled_error(message, fg='red', bold=True, **style_kwargs)` "
            "function to `src/click/utils.py` that styles the message using "
            "`click.style()` (imported from `.termui`) and writes it to stderr "
            "via `echo(..., err=True)`. Export it from `src/click/__init__.py`."
        ),
    },
    {
        "slug": "task-3",
        "area": "env var fallback",
        "name": "innodata/click-envvar-default",
        "short": "Add envvar_default() lazy default factory",
        "hint": (
            "Add an `envvar_default(envvar, default=None)` function to "
            "`src/click/decorators.py` that returns a zero-argument callable "
            "suitable as a `default=` value for `@click.option`. The callable "
            "reads the named environment variable at call time and returns its "
            "value, or `default` if the variable is unset. "
            "Export it from `src/click/__init__.py`."
        ),
    },
    {
        "slug": "task-4",
        "area": "parameter type coercion",
        "name": "innodata/click-csv-type",
        "short": "Add click.CSV parameter type",
        "hint": (
            "Add a `CSVParamType(ParamType)` subclass to `src/click/types.py` "
            "that converts a comma-separated string into a Python list of "
            "stripped strings. Its `name` should be `'csv'`. "
            "Export a singleton `CSV = CSVParamType()` from "
            "`src/click/__init__.py` (like `INT`, `STRING`, etc.)."
        ),
    },
    {
        "slug": "task-5",
        "area": "group lifecycle hooks",
        "name": "innodata/click-group-hooks",
        "short": "Add before_invoke / after_invoke hooks to Group",
        "hint": (
            "Add `before_invoke_hooks` and `after_invoke_hooks` lists to "
            "`click.Group.__init__` in `src/click/core.py`. Each is a list of "
            "callables that receive `(ctx)`. Call `before_invoke_hooks` just "
            "before the resolved subcommand's `invoke()`, and `after_invoke_hooks` "
            "just after, inside `MultiCommand.invoke`. Add "
            "`add_before_invoke_hook(fn)` and `add_after_invoke_hook(fn)` "
            "methods to `Group`. No new exports needed."
        ),
    },
]

# ── Gemini client (lazy) ──────────────────────────────────────────────────────
_client: "genai.Client | None" = None


def _get_client() -> "genai.Client":
    global _client
    if _client is None:
        _client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    return _client


def ask(prompt: str, *, temperature: float = 0.2) -> str:
    time.sleep(5)
    model = GEMINI_MODEL
    for attempt in range(_RATE_RETRIES + 1):
        try:
            resp = _get_client().models.generate_content(
                model=model,
                contents=prompt,
                config=gtypes.GenerateContentConfig(temperature=temperature),
            )
            return resp.text.strip()
        except Exception as e:
            msg = str(e)
            is_503 = "503" in msg or "UNAVAILABLE" in msg
            is_429 = "429" in msg or "RESOURCE_EXHAUSTED" in msg
            if is_503 and attempt == _RATE_RETRIES and model == GEMINI_MODEL:
                print(f"    503 persists — falling back to {GEMINI_FALLBACK}")
                model = GEMINI_FALLBACK
                attempt = 0  # reset retry count for fallback
                time.sleep(_RATE_BACKOFF_SEC)
                continue
            if (is_429 or is_503) and attempt < _RATE_RETRIES:
                wait = _RATE_BACKOFF_SEC * (attempt + 1)
                print(f"    rate-limit ({msg[:60]}) — retry {attempt+1}/{_RATE_RETRIES} in {wait}s")
                time.sleep(wait)
                continue
            raise


# ── Helpers ───────────────────────────────────────────────────────────────────
def extract_block(text: str, lang: str = "") -> str:
    """Extract first fenced code block matching lang (or any if lang='')."""
    pattern = rf"```{re.escape(lang)}\s*\n(.*?)```" if lang else r"```[^\n]*\n(.*?)```"
    m = re.search(pattern, text, re.DOTALL)
    return m.group(1).rstrip() if m else text.strip()


def read_click_sources() -> str:
    """Compact summary of key click source files (first 120 lines each)."""
    files = ["utils.py", "core.py", "types.py", "decorators.py", "__init__.py"]
    parts = []
    for f in files:
        lines = (CLICK_SRC / f).read_text().splitlines()[:120]
        parts.append(f"### {f} (first {len(lines)} lines)\n" + "\n".join(lines))
    return "\n\n".join(parts)


def reset_click_repo() -> None:
    subprocess.run(["git", "checkout", "--", "."], cwd=REPO_DIR,
                   check=True, capture_output=True)
    subprocess.run(["git", "clean", "-fd"], cwd=REPO_DIR,
                   check=True, capture_output=True)


def run_pytest_local(test_file: Path) -> tuple[bool, str]:
    """Run pytest against the current (possibly patched) click in REPO_DIR."""
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO_DIR / "src")
    result = subprocess.run(
        [str(VENV_PYTHON), "-m", "pytest", str(test_file),
         "-v", "-W", "ignore::pytest.PytestRemovedIn10Warning"],
        capture_output=True, text=True, env=env, cwd=str(REPO_DIR),
    )
    return result.returncode == 0, result.stdout + result.stderr


def apply_patch(patch_script: str) -> tuple[bool, str]:
    """Run solve.sh with /app/click/src/click replaced by the real CLICK_SRC."""
    script = patch_script.replace("/app/click/src/click", str(CLICK_SRC))
    result = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
    return result.returncode == 0, result.stdout + result.stderr


# ── Per-task generation ───────────────────────────────────────────────────────
def generate_task(task_meta: dict, sources_summary: str) -> dict:
    slug  = task_meta["slug"]
    area  = task_meta["area"]
    hint  = task_meta["hint"]
    name  = task_meta["name"]
    short = task_meta["short"]

    print(f"\n{'='*60}\n  Generating {slug}: {area}\n{'='*60}")

    existing_dir = OUT_DIR / slug
    # Work in a temp dir; only replace existing_dir if pytest passes
    task_dir = OUT_DIR / f"{slug}_tmp"
    if task_dir.exists():
        shutil.rmtree(task_dir)
    task_dir.mkdir(parents=True)
    (task_dir / "solution").mkdir()
    (task_dir / "tests").mkdir()

    test_filename = f"test_{slug.replace('-', '_')}.py"

    # 1. instruction.md ────────────────────────────────────────────────────────
    print("  [1/4] instruction.md …")
    instruction_md = ask(textwrap.dedent(f"""
        Write a concise instruction.md for an AI coding task on `pallets/click` 8.1.8
        (commit 934813e4d421071a1b3db3973c02fe2721359a6e).

        Area: {area}
        Feature: {short}
        Hint (internal, do NOT reveal): {hint}

        The markdown must:
        1. State the repo and commit SHA.
        2. List exact requirements the agent must satisfy.
        3. Show a minimal Python usage example in a code block.
        4. Contain NO solution code or implementation details.

        Output ONLY the raw markdown, no fences.
    """).strip())
    (task_dir / "instruction.md").write_text(instruction_md)

    # 2. solve.sh ──────────────────────────────────────────────────────────────
    print("  [2/4] solution/solve.sh …")
    solve_raw = ask(textwrap.dedent(f"""
        Implement this feature in pallets/click 8.1.8 via a bash script.

        Feature: {short}
        Hint: {hint}

        Relevant source (truncated):
        {sources_summary}

        Rules for the script:
        - First line: #!/bin/bash
        - Second line: set -e
        - Use CLICK_SRC="/app/click/src/click" as the base path.
        - Append Python code with: cat >> "$CLICK_SRC/file.py" << 'PYEOF' ... PYEOF
        - Add exports with: echo "from .module import X as X" >> "$CLICK_SRC/__init__.py"
        - No comments. No network calls. No pip installs.
        - The appended Python must be syntactically correct and complete.

        Output ONLY the script inside a ```bash ... ``` fence.
    """).strip())
    solve_sh = extract_block(solve_raw, "bash")
    if not solve_sh.startswith("#!/"):
        solve_sh = "#!/bin/bash\nset -e\n\n" + solve_sh
    (task_dir / "solution" / "solve.sh").write_text(solve_sh)

    # 3. test file ─────────────────────────────────────────────────────────────
    print("  [3/4] tests/ …")
    test_raw = ask(textwrap.dedent(f"""
        Write pytest tests for this new click 8.1.8 feature.

        Feature: {short}
        Hint: {hint}

        Requirements:
        - File name: {test_filename}
        - Import click and from click.testing import CliRunner.
        - Exactly 3 test functions, all named test_*.
        - Each test must FAIL on unpatched click 8.1.8 and PASS after the patch.
        - Self-contained; no external deps beyond click and pytest.
        - Use CliRunner for CLI-level tests where appropriate.

        Output ONLY the Python code inside a ```python ... ``` fence.
    """).strip())
    test_py = extract_block(test_raw, "python")
    (task_dir / "tests" / test_filename).write_text(test_py)

    # 4. Auto-repair loop ──────────────────────────────────────────────────────
    print(f"  [4/4] Auto-repair (max {MAX_REPAIR} tries) …")
    repair_log = []
    repaired = False

    for attempt in range(1, MAX_REPAIR + 1):
        print(f"    attempt {attempt}/{MAX_REPAIR} …")
        reset_click_repo()

        ok, patch_out = apply_patch((task_dir / "solution" / "solve.sh").read_text())
        if not ok:
            error_ctx = f"solve.sh failed:\n{patch_out}"
        else:
            ok, test_out = run_pytest_local(task_dir / "tests" / test_filename)
            error_ctx = test_out if not ok else ""

        if ok:
            print(f"    ✓ pass on attempt {attempt}")
            repaired = True
            repair_log.append({"attempt": attempt, "status": "pass"})
            break

        repair_log.append({"attempt": attempt, "status": "fail",
                            "error": error_ctx[:600]})
        print(f"    ✗ fail — asking Gemini to repair …")

        if attempt == MAX_REPAIR:
            break

        repair_raw = ask(textwrap.dedent(f"""
            A click 8.1.8 patch + test failed. Fix BOTH files.

            Feature: {short}
            Hint: {hint}

            Current solve.sh:
            ```bash
            {(task_dir / "solution" / "solve.sh").read_text()}
            ```

            Current {test_filename}:
            ```python
            {(task_dir / "tests" / test_filename).read_text()}
            ```

            Error:
            {error_ctx[:1000]}

            Rules:
            - solve.sh must use CLICK_SRC="/app/click/src/click"
            - {test_filename} must have exactly 3 test_* functions
            - Tests must FAIL on unpatched click and PASS after the patch

            Reply with exactly two fenced blocks:
            1. ```bash ... ``` — fixed solve.sh
            2. ```python ... ``` — fixed {test_filename}
        """).strip(), temperature=0.1)

        bash_blocks = re.findall(r"```bash\s*\n(.*?)```", repair_raw, re.DOTALL)
        py_blocks   = re.findall(r"```python\s*\n(.*?)```", repair_raw, re.DOTALL)

        if bash_blocks:
            new_sh = bash_blocks[0].rstrip()
            if not new_sh.startswith("#!/"):
                new_sh = "#!/bin/bash\nset -e\n\n" + new_sh
            (task_dir / "solution" / "solve.sh").write_text(new_sh)
        if py_blocks:
            (task_dir / "tests" / test_filename).write_text(py_blocks[0].rstrip())

    reset_click_repo()

    if not repaired and existing_dir.exists():
        print(f"  ! pytest never passed — keeping existing {slug}")
        shutil.rmtree(task_dir)
        test_src = (existing_dir / "tests" / test_filename).read_text()
        fns = re.findall(r"^def (test_\w+)", test_src, re.MULTILINE)
        ftp_ids = [f"{test_filename}::{fn}" for fn in fns[:3]]
        ptp_ids = [
            "tests/test_basic.py::test_basic_functionality",
            "tests/test_basic.py::test_repr",
            "tests/test_testing.py::test_runner",
        ]
        return {
            "slug": slug, "area": area,
            "repaired": False, "repair_attempts": len(repair_log),
            "repair_log": repair_log, "kept_existing": True,
        }

    # Collect actual test function names for JSON lists
    test_src  = (task_dir / "tests" / test_filename).read_text()
    fns       = re.findall(r"^def (test_\w+)", test_src, re.MULTILINE)
    ftp_ids   = [f"{test_filename}::{fn}" for fn in fns[:3]]
    ptp_ids   = [
        "tests/test_basic.py::test_basic_functionality",
        "tests/test_basic.py::test_repr",
        "tests/test_testing.py::test_runner",
    ]
    (task_dir / "tests" / "fail_to_pass.json").write_text(json.dumps(ftp_ids, indent=2))
    (task_dir / "tests" / "pass_to_pass.json").write_text(json.dumps(ptp_ids, indent=2))

    # Promote temp dir → final dir
    if existing_dir.exists():
        shutil.rmtree(existing_dir)
    task_dir.rename(existing_dir)
    task_dir = existing_dir

    # Copy static infrastructure from template
    for subdir in ["environment"]:
        dst = task_dir / subdir
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(TEMPLATE_DIR / subdir, dst)
        # Always use a fresh click-src from the repo (not the template copy)
        env_click_src = dst / "click-src"
        if env_click_src.exists():
            shutil.rmtree(env_click_src)
        shutil.copytree(REPO_DIR, env_click_src)

    for fname in ["test.sh", "Dockerfile", "pkgs"]:
        src = TEMPLATE_DIR / "tests" / fname
        dst = task_dir / "tests" / fname
        if not src.exists():
            continue
        if src.is_dir():
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(src, dst)
        else:
            shutil.copy2(src, dst)
    # Fresh click-src for verifier
    test_click_src = task_dir / "tests" / "click-src"
    if test_click_src.exists():
        shutil.rmtree(test_click_src)
    shutil.copytree(REPO_DIR, test_click_src)

    # task.toml
    (task_dir / "task.toml").write_text(textwrap.dedent(f"""\
        schema_version = "1.4"

        [task]
        name = "{name}"
        version = "1.0.0"
        description = "{short}"

        [metadata]

        [environment]
        build_timeout_sec = 300.0

        [agent]
        timeout_sec = 900.0

        [verifier]
        timeout_sec = 300.0
        environment_mode = "shared"
    """))

    return {
        "slug": slug,
        "area": area,
        "repaired": repaired,
        "repair_attempts": len(repair_log),
        "repair_log": repair_log,
    }


# ── Harbor run ────────────────────────────────────────────────────────────────
def harbor_run(task_path: Path, agent: str, logs_out: Path) -> dict:
    logs_out.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        [str(VENV_HARBOR), "run",
         "-p", str(task_path),
         "-a", agent,
         "-k", "1",
         "-o", str(logs_out),
         "-y"],
        capture_output=True, text=True,
    )
    output = result.stdout + result.stderr

    reward = None
    # Parse from the Reward table: look for the row after "Reward" header
    # Table format: │ 0.0    │     1 │
    in_reward_table = False
    for line in output.splitlines():
        if "Reward" in line and "Count" in line:
            in_reward_table = True
            continue
        if in_reward_table:
            m = re.search(r"[|\u2502]\s*([\d.]+)\s*[|\u2502]", line)
            if m:
                try:
                    reward = float(m.group(1))
                    break
                except ValueError:
                    pass
    # Fallback: Mean line
    if reward is None:
        m = re.search(r"Mean:\s*([\d.]+)", output)
        if m:
            reward = float(m.group(1))

    return {
        "agent": agent,
        "reward": reward,
        "exit_code": result.returncode,
        "output_tail": output[-600:],
    }


# ── Main ──────────────────────────────────────────────────────────────────────
def main() -> None:
    OUT_DIR.mkdir(exist_ok=True)
    LOGS_DIR.mkdir(exist_ok=True)

    sources_summary = read_click_sources()
    generation_results = []

    for task_meta in TASKS:
        gen = generate_task(task_meta, sources_summary)
        generation_results.append(gen)

    print(f"\n{'='*60}\n  Running harbor validation on all 5 tasks\n{'='*60}")

    validation_results = []
    for task_meta in TASKS:
        slug      = task_meta["slug"]
        task_path = OUT_DIR / slug

        print(f"\n  [{slug}] nop …")
        nop = harbor_run(task_path, "nop",
                         LOGS_DIR / "generated" / slug / "nop")
        print(f"    reward={nop['reward']}")

        print(f"  [{slug}] oracle …")
        oracle = harbor_run(task_path, "oracle",
                            LOGS_DIR / "generated" / slug / "oracle")
        print(f"    reward={oracle['reward']}")

        gen_info = next(g for g in generation_results if g["slug"] == slug)
        nop_pass    = nop["reward"] == 0.0
        oracle_pass = oracle["reward"] == 1.0
        validation_results.append({
            "slug":           slug,
            "area":           task_meta["area"],
            "name":           task_meta["name"],
            "generation":     gen_info,
            "nop_reward":     nop["reward"],
            "oracle_reward":  oracle["reward"],
            "nop_pass":       nop_pass,
            "oracle_pass":    oracle_pass,
            "nop_details":    nop,
            "oracle_details": oracle,
        })

    passed = sum(1 for r in validation_results if r["nop_pass"] and r["oracle_pass"])
    report = {
        "summary": {
            "total":  len(validation_results),
            "passed": passed,
            "failed": len(validation_results) - passed,
        },
        "tasks": validation_results,
    }
    REPORT_PATH.write_text(json.dumps(report, indent=2))
    print(f"\n{'='*60}")
    print(f"  Report → {REPORT_PATH}")
    print(f"  Passed: {passed}/{len(validation_results)}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
