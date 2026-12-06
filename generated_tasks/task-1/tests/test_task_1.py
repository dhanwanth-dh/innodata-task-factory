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
