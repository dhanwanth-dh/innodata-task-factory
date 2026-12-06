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
