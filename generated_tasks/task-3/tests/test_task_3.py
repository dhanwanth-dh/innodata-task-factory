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
