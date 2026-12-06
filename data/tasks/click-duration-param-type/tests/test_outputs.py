"""Feature tests for the ``Duration`` parameter type."""

import pytest

import click
from click.testing import CliRunner


@pytest.fixture()
def runner():
    return CliRunner()


def _make_command(type_):
    @click.command()
    @click.option("--wait", type=type_, default=None)
    def cmd(wait):
        click.echo(repr(wait))

    return cmd


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("90", 90),
        ("1h", 3600),
        ("1h30m", 5400),
        ("1h 30m", 5400),
        ("500ms", 0.5),
        ("1.5h", 5400),
        ("1w", 604800),
        ("90s", 90),
        ("2m", 120),
        ("3d", 259200),
    ],
)
def test_converts_common_spans(runner, value, expected):
    result = runner.invoke(_make_command(click.Duration()), ["--wait", value])
    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == repr(expected)
    assert type(click.Duration()(value, None, None)) is type(expected)


def test_sub_second_units_convert_approximately():
    # Micro/nano seconds land in binary floats, so compare with a tolerance.
    assert abs(click.Duration()("100us", None, None) - 0.0001) < 1e-12
    assert abs(click.Duration()("1ns", None, None) - 1e-09) < 1e-15


def test_int_result_for_whole_seconds_float_for_remainder(runner):
    assert isinstance(click.Duration()("1h30m", None, None), int)
    assert not isinstance(click.Duration()("1h30m", None, None), float)
    assert isinstance(click.Duration()("1500ms", None, None), float)


def test_units_are_case_insensitive():
    assert click.Duration()("1H30M", None, None) == 5400
    assert click.Duration()("500MS", None, None) == 0.5


def test_negative_allowed_by_default():
    assert click.Duration()("-1.5h", None, None) == -5400


def test_allow_negative_false_rejects():
    with pytest.raises(click.BadParameter) as excinfo:
        click.Duration(allow_negative=False)("-5s", None, None)
    assert "negative" in str(excinfo.value).lower()


def test_default_unit_changes_bare_numbers():
    assert click.Duration(default_unit="m")("5", None, None) == 300
    assert click.Duration(default_unit="h")("2", None, None) == 7200


def test_invalid_default_unit_raises_value_error():
    with pytest.raises(ValueError):
        click.Duration(default_unit="fortnight")


@pytest.mark.parametrize("bad", ["", "   ", "abc", "5x", "1hour", "h"])
def test_invalid_values_fail_as_bad_parameter(runner, bad):
    result = runner.invoke(_make_command(click.Duration()), ["--wait", bad])
    assert result.exit_code == 2, result.output
    assert "Invalid value" in result.output


def test_unknown_unit_is_named_in_error(runner):
    result = runner.invoke(
        _make_command(click.Duration()), ["--wait", "5x"]
    )
    assert result.exit_code == 2
    assert "x" in result.output


def test_number_value_uses_default_unit():
    assert click.Duration() (120, None, None) == 120
    assert click.Duration(default_unit="m")(2, None, None) == 120


def test_boolean_is_not_treated_as_number():
    with pytest.raises(click.BadParameter):
        click.Duration()(True, None, None)


def test_registered_in_click_namespace():
    assert click.Duration is not None
    assert isinstance(click.Duration(), click.ParamType)


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        (0, "0s"),
        (5400, "1h30m"),
        (86400, "1d"),
        (604800, "1w"),
        (90, "1m30s"),
        (0.5, "500ms"),
        (-5400, "-1h30m"),
    ],
)
def test_format_duration_is_canonical(seconds, expected):
    assert click.Duration.format_duration(seconds) == expected


def test_usage_error_shows_type_name(runner):
    result = runner.invoke(_make_command(click.Duration()), ["--wait", "bogus"])
    assert result.exit_code == 2
    assert "duration" in result.output.lower()
