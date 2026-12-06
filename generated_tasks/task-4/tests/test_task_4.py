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
