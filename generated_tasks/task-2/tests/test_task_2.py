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
