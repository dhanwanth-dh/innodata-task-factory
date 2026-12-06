import sys
import click
from click.testing import CliRunner


def test_echo_error_exists():
    assert hasattr(click, "echo_error"), "click.echo_error not found"


def test_echo_error_to_stderr():
    runner = CliRunner(mix_stderr=False)

    @click.command()
    def cmd():
        click.echo_error("oops")

    result = runner.invoke(cmd)
    assert result.output == ""
    assert result.stderr == "oops\n"


def test_echo_error_default_err_true():
    """echo_error with no file arg must go to stderr, not stdout."""
    runner = CliRunner(mix_stderr=False)

    @click.command()
    def cmd():
        click.echo_error("err-msg")
        click.echo("out-msg")

    result = runner.invoke(cmd)
    assert "out-msg" in result.output
    assert "err-msg" not in result.output
    assert "err-msg" in result.stderr
