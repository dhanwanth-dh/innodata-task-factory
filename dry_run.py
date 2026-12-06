# dry_run.py - Validates the factory pipeline end-to-end without Gemini.
# Uses hardcoded correct patches for all 5 tasks.
import json
import os
import re
import shutil
import subprocess
import textwrap
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent))
import factory

# ---------------------------------------------------------------------------
# Hardcoded correct patches (solve_sh + test_py) for each of the 5 tasks
# ---------------------------------------------------------------------------

TASK1_SOLVE = """\
#!/bin/bash
set -e
CLICK_SRC="/app/click/src/click"

cat >> "$CLICK_SRC/utils.py" << 'PYEOF'


def validate_range(value, validator, ctx=None, param=None):
    if validator is not None and value is not None and not validator(value):
        from .exceptions import BadParameter
        raise BadParameter(
            "Value {!r} did not pass the range_validator check.".format(value),
            ctx=ctx, param=param,
        )
    return value
PYEOF

echo "from .utils import validate_range as validate_range" >> "$CLICK_SRC/__init__.py"
"""

TASK1_TEST = """\
import pytest
import click
from click.testing import CliRunner


def test_validate_range_exists():
    assert hasattr(click, "validate_range")


def test_validate_range_passes():
    result = click.validate_range(5, lambda v: v > 0)
    assert result == 5


def test_validate_range_raises():
    with pytest.raises(click.BadParameter):
        click.validate_range(-1, lambda v: v > 0)
"""

TASK2_SOLVE = """\
#!/bin/bash
set -e
CLICK_SRC="/app/click/src/click"

cat >> "$CLICK_SRC/utils.py" << 'PYEOF'


def styled_error(message, fg='red', bold=True, **style_kwargs):
    from .termui import style as _style
    echo(_style(message, fg=fg, bold=bold, **style_kwargs), err=True)
PYEOF

echo "from .utils import styled_error as styled_error" >> "$CLICK_SRC/__init__.py"
"""

TASK2_TEST = """\
import inspect
import click
from click.testing import CliRunner


def test_styled_error_exists():
    assert hasattr(click, "styled_error")


def test_styled_error_writes_to_stderr():
    runner = CliRunner(mix_stderr=False)

    @click.command()
    def cmd():
        click.styled_error("boom")

    result = runner.invoke(cmd)
    assert result.output == ""
    assert "boom" in result.stderr


def test_styled_error_signature():
    sig = inspect.signature(click.styled_error)
    assert "message" in sig.parameters
    assert "fg" in sig.parameters
"""

TASK3_SOLVE = """\
#!/bin/bash
set -e
CLICK_SRC="/app/click/src/click"

cat >> "$CLICK_SRC/decorators.py" << 'PYEOF'


def envvar_default(envvar, default=None):
    import os as _os
    def _default():
        return _os.environ.get(envvar, default)
    return _default
PYEOF

echo "from .decorators import envvar_default as envvar_default" >> "$CLICK_SRC/__init__.py"
"""

TASK3_TEST = """\
import click
from click.testing import CliRunner


def test_envvar_default_exists():
    assert hasattr(click, "envvar_default")


def test_envvar_default_reads_env(monkeypatch):
    monkeypatch.setenv("MY_TEST_VAR", "hello")
    fn = click.envvar_default("MY_TEST_VAR", "fallback")
    assert fn() == "hello"


def test_envvar_default_fallback(monkeypatch):
    monkeypatch.delenv("MY_TEST_VAR", raising=False)
    fn = click.envvar_default("MY_TEST_VAR", "fallback")
    assert fn() == "fallback"
"""

TASK4_SOLVE = """\
#!/bin/bash
set -e
CLICK_SRC="/app/click/src/click"

cat >> "$CLICK_SRC/types.py" << 'PYEOF'


class CSVParamType(ParamType):
    name = "csv"

    def convert(self, value, param, ctx):
        if isinstance(value, list):
            return value
        return [item.strip() for item in value.split(",")]

    def __repr__(self):
        return "CSV"


CSV = CSVParamType()
PYEOF

echo "from .types import CSV as CSV" >> "$CLICK_SRC/__init__.py"
"""

TASK4_TEST = """\
import click
from click.testing import CliRunner


def test_csv_type_exists():
    assert hasattr(click, "CSV")


def test_csv_converts_string():
    runner = CliRunner()

    @click.command()
    @click.option("--items", type=click.CSV)
    def cmd(items):
        click.echo(repr(items))

    result = runner.invoke(cmd, ["--items", "a,b,c"])
    assert result.exit_code == 0
    assert "['a', 'b', 'c']" in result.output


def test_csv_strips_whitespace():
    runner = CliRunner()

    @click.command()
    @click.option("--items", type=click.CSV)
    def cmd(items):
        click.echo(repr(items))

    result = runner.invoke(cmd, ["--items", " x , y , z "])
    assert result.exit_code == 0
    assert "'x'" in result.output
    assert "'y'" in result.output
"""

TASK5_SOLVE = """\
#!/bin/bash
set -e
CLICK_SRC="/app/click/src/click"

cat >> "$CLICK_SRC/core.py" << 'PYEOF'


_orig_group_init = Group.__init__


def _group_init_with_hooks(self, *args, **kwargs):
    _orig_group_init(self, *args, **kwargs)
    self.before_invoke_hooks = []
    self.after_invoke_hooks = []


def _add_before_invoke_hook(self, fn):
    self.before_invoke_hooks.append(fn)


def _add_after_invoke_hook(self, fn):
    self.after_invoke_hooks.append(fn)


Group.__init__ = _group_init_with_hooks
Group.add_before_invoke_hook = _add_before_invoke_hook
Group.add_after_invoke_hook = _add_after_invoke_hook

_orig_multicommand_invoke = MultiCommand.invoke


def _multicommand_invoke_with_hooks(self, ctx):
    if isinstance(self, Group):
        for hook in getattr(self, 'before_invoke_hooks', []):
            hook(ctx)
    result = _orig_multicommand_invoke(self, ctx)
    if isinstance(self, Group):
        for hook in getattr(self, 'after_invoke_hooks', []):
            hook(ctx)
    return result


MultiCommand.invoke = _multicommand_invoke_with_hooks
PYEOF
"""

TASK5_TEST = """\
import click
from click.testing import CliRunner


def test_group_has_hook_methods():
    @click.group()
    def cli():
        pass
    assert hasattr(cli, "add_before_invoke_hook")
    assert hasattr(cli, "add_after_invoke_hook")


def test_before_invoke_hook_called():
    called = []
    runner = CliRunner()

    @click.group()
    def cli():
        pass

    @cli.command()
    def sub():
        click.echo("sub")

    cli.add_before_invoke_hook(lambda ctx: called.append("before"))
    result = runner.invoke(cli, ["sub"])
    assert result.exit_code == 0
    assert "before" in called


def test_after_invoke_hook_called():
    called = []
    runner = CliRunner()

    @click.group()
    def cli():
        pass

    @cli.command()
    def sub():
        click.echo("sub")

    cli.add_after_invoke_hook(lambda ctx: called.append("after"))
    result = runner.invoke(cli, ["sub"])
    assert result.exit_code == 0
    assert "after" in called
"""

PATCHES = {
    "task-1": {"solve_sh": TASK1_SOLVE, "test_py": TASK1_TEST},
    "task-2": {"solve_sh": TASK2_SOLVE, "test_py": TASK2_TEST},
    "task-3": {"solve_sh": TASK3_SOLVE, "test_py": TASK3_TEST},
    "task-4": {"solve_sh": TASK4_SOLVE, "test_py": TASK4_TEST},
    "task-5": {"solve_sh": TASK5_SOLVE, "test_py": TASK5_TEST},
}

PTP_IDS = [
    "tests/test_basic.py::test_basic_functionality",
    "tests/test_basic.py::test_repr",
    "tests/test_testing.py::test_runner",
]


def run_task(slug, patch):
    print("\n" + "=" * 60)
    print("  Dry-run " + slug)
    print("=" * 60)
    task_meta = next(t for t in factory.TASKS if t["slug"] == slug)
    task_dir = factory.OUT_DIR / slug
    task_dir.mkdir(parents=True, exist_ok=True)
    (task_dir / "solution").mkdir(exist_ok=True)
    (task_dir / "tests").mkdir(exist_ok=True)

    test_filename = "test_{}.py".format(slug.replace("-", "_"))
    (task_dir / "solution" / "solve.sh").write_text(patch["solve_sh"])
    (task_dir / "tests" / test_filename).write_text(patch["test_py"])

    # Repair loop (single attempt in dry-run, no Gemini)
    repair_log = []
    repaired = False
    for attempt in range(1, factory.MAX_REPAIR + 1):
        print("  attempt {} ...".format(attempt))
        factory.reset_click_repo()
        ok, patch_out = factory.apply_patch(patch["solve_sh"])
        if not ok:
            error_ctx = "solve.sh failed:\n" + patch_out
        else:
            ok, test_out = factory.run_pytest_local(task_dir / "tests" / test_filename)
            error_ctx = test_out if not ok else ""
        if ok:
            print("  pass")
            repaired = True
            repair_log.append({"attempt": attempt, "status": "pass"})
            break
        repair_log.append({"attempt": attempt, "status": "fail",
                            "error": error_ctx[:400]})
        print("  fail:\n" + error_ctx[:300])
        break  # no Gemini in dry-run

    factory.reset_click_repo()

    # Write JSON test lists
    fns = re.findall(r"^def (test_\w+)", patch["test_py"], re.MULTILINE)
    ftp_ids = ["{}::{}".format(test_filename, fn) for fn in fns[:3]]
    (task_dir / "tests" / "fail_to_pass.json").write_text(
        json.dumps(ftp_ids, indent=2))
    (task_dir / "tests" / "pass_to_pass.json").write_text(
        json.dumps(PTP_IDS, indent=2))

    # Copy static infra - always use fresh click-src from repo
    env_dst = task_dir / "environment"
    if env_dst.exists():
        shutil.rmtree(env_dst)
    shutil.copytree(factory.TEMPLATE_DIR / "environment", env_dst)
    env_click_src = env_dst / "click-src"
    if env_click_src.exists():
        shutil.rmtree(env_click_src)
    shutil.copytree(factory.REPO_DIR, env_click_src)

    for fname in ["test.sh", "Dockerfile", "pkgs"]:
        src = factory.TEMPLATE_DIR / "tests" / fname
        dst = task_dir / "tests" / fname
        if not src.exists():
            continue
        if src.is_dir():
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(src, dst)
        else:
            shutil.copy2(src, dst)
    test_click_src = task_dir / "tests" / "click-src"
    if test_click_src.exists():
        shutil.rmtree(test_click_src)
    shutil.copytree(factory.REPO_DIR, test_click_src)

    # instruction.md
    (task_dir / "instruction.md").write_text(
        "# {}\n\n{}\n".format(task_meta["short"], task_meta["hint"][:300]))

    # task.toml
    (task_dir / "task.toml").write_text(textwrap.dedent("""\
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
    """).format(name=task_meta["name"], short=task_meta["short"]))

    return {"slug": slug, "repaired": repaired, "repair_log": repair_log}


def main():
    factory.OUT_DIR.mkdir(exist_ok=True)
    factory.LOGS_DIR.mkdir(exist_ok=True)

    gen_results = []
    for slug, patch in PATCHES.items():
        gen_results.append(run_task(slug, patch))

    print("\n" + "=" * 60)
    print("  Harbor validation")
    print("=" * 60)

    validation_results = []
    for task_meta in factory.TASKS:
        slug = task_meta["slug"]
        task_path = factory.OUT_DIR / slug

        print("\n  [{}] nop ...".format(slug))
        nop = factory.harbor_run(
            task_path, "nop",
            factory.LOGS_DIR / "generated" / slug / "nop")
        print("    reward={}".format(nop["reward"]))

        print("  [{}] oracle ...".format(slug))
        oracle = factory.harbor_run(
            task_path, "oracle",
            factory.LOGS_DIR / "generated" / slug / "oracle")
        print("    reward={}".format(oracle["reward"]))

        gen_info = next(g for g in gen_results if g["slug"] == slug)
        nop_pass = nop["reward"] == 0.0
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

    passed = sum(1 for r in validation_results
                 if r["nop_pass"] and r["oracle_pass"])
    report = {
        "summary": {
            "total":  len(validation_results),
            "passed": passed,
            "failed": len(validation_results) - passed,
        },
        "tasks": validation_results,
    }
    factory.REPORT_PATH.write_text(json.dumps(report, indent=2))
    print("\n" + "=" * 60)
    print("  Report -> {}".format(factory.REPORT_PATH))
    print("  Passed: {}/{}".format(passed, len(validation_results)))
    print("=" * 60 + "\n")


if __name__ == "__main__":
    main()
