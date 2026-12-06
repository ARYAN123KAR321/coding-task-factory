"""Task 1 -- a ``Duration`` parameter type that parses human time spans.

Variation axis: **new type conversion + canonical formatting**. The agent must
invent a conversion rule and its reverse (display) formatting, neither of which
exists anywhere in click 8.1.8.
"""

from __future__ import annotations

from ..models import Append, Blueprint, Replace

_TYPES = "src/click/types.py"
_INIT = "src/click/__init__.py"

_DURATION_CODE = r'''

class Duration(ParamType):
    """Convert a human readable time span into a number of seconds.

    A value is a sequence of ``<quantity><unit>`` pairs separated by
    whitespace, for example ``1h30m``, ``2 days`` or ``500ms``. The
    recognised units are:

    =========  ==========
    Unit       Seconds
    =========  ==========
    ``ns``     1e-9
    ``us``     1e-6
    ``ms``     1e-3
    ``s``      1
    ``m``      60
    ``h``      3600
    ``d``      86400
    ``w``      604800
    =========  ==========

    Quantities may be integers or floats and may be signed. A bare number
    with no unit is interpreted using ``default_unit``.

    :param default_unit: Unit applied to a quantity that has none. Defaults
        to ``"s"``, so ``90`` means ``90s``.
    :param allow_negative: Whether a negative total is accepted. Defaults to
        ``True``. When ``False`` a negative value fails validation.
    :param name: Name of the type used in usage strings and error messages.

    .. versionadded:: 8.2.0
    """

    #: Unit suffix mapped to its length in seconds.
    units: t.ClassVar[t.Dict[str, float]] = {
        "ns": 1e-9,
        "us": 1e-6,
        "ms": 1e-3,
        "s": 1,
        "m": 60,
        "h": 3600,
        "d": 86400,
        "w": 604800,
    }

    name = "duration"

    def __init__(
        self,
        default_unit: str = "s",
        allow_negative: bool = True,
    ) -> None:
        if default_unit not in self.units:
            raise ValueError(
                f"Invalid default unit {default_unit!r}, must be one of"
                f" {', '.join(sorted(self.units))}."
            )

        self.default_unit = default_unit
        self.allow_negative = allow_negative

    def to_info_dict(self) -> t.Dict[str, t.Any]:
        info_dict = super().to_info_dict()
        info_dict["default_unit"] = self.default_unit
        info_dict["allow_negative"] = self.allow_negative
        return info_dict

    def convert(
        self, value: t.Any, param: t.Optional["Parameter"], ctx: t.Optional["Context"]
    ) -> t.Any:
        if isinstance(value, bool):
            self.fail(
                _("{value!r} is not a valid duration.").format(value=value),
                param,
                ctx,
            )

        if isinstance(value, (int, float)):
            seconds = float(value) * self.units[self.default_unit]
        else:
            text = "" if value is None else str(value)

            if not text.strip():
                self.fail(_("A duration cannot be empty."), param, ctx)

            seconds = self._parse(text, param, ctx)

        if seconds < 0 and not self.allow_negative:
            self.fail(_("A duration cannot be negative."), param, ctx)

        if seconds == int(seconds):
            return int(seconds)

        return seconds

    def _parse(self, text: str, param, ctx) -> float:  # type: ignore[override]
        import re

        pair = re.compile(r"([+-]?\d+(?:\.\d+)?)([A-Za-z]*)")
        total = 0.0
        saw_any = False

        for token in text.split():
            # The whole token must be covered by (number + optional unit)
            # pairs, or the value is not a duration.
            covered = "".join(m.group(0) for m in pair.finditer(token))

            if covered != token:
                self.fail(
                    _("{value!r} is not a valid duration.").format(value=text),
                    param,
                    ctx,
                )

            for number, unit in pair.findall(token):
                saw_any = True
                key = unit.lower() or self.default_unit

                if key not in self.units:
                    self.fail(
                        ngettext(
                            "{unit!r} is not a valid time unit.",
                            "{unit!r} is not a valid time unit.",
                            1,
                        ).format(unit=unit),
                        param,
                        ctx,
                    )

                total += float(number) * self.units[key]

        if not saw_any:
            self.fail(
                _("{value!r} is not a valid duration.").format(value=text),
                param,
                ctx,
            )

        return total

    def get_metavar(self, param: "Parameter") -> str:
        return "DURATION"

    @classmethod
    def format_duration(cls, seconds: t.Union[int, float]) -> str:
        """Render *seconds* back into a compact human readable span.

        Only the largest possible units are used and zero components are
        omitted, so ``5400`` becomes ``1h30m`` and ``86400`` becomes ``1d``.
        A sub-second remainder is rendered with ``ms``. ``0`` renders as
        ``0s``.
        """
        if seconds == 0:
            return "0s"

        sign = "-" if seconds < 0 else ""
        remaining = abs(float(seconds))

        if remaining < 1:
            milliseconds = round(remaining * 1000)
            return f"{sign}{milliseconds}ms" if milliseconds else "0s"

        parts = []
        for key in ("w", "d", "h", "m"):
            size = cls.units[key]
            if remaining >= size:
                count = int(remaining // size)
                remaining -= count * size
                parts.append(f"{count}{key}")

        if remaining:
            if remaining < 1:
                milliseconds = round(remaining * 1000)
                if milliseconds:
                    parts.append(f"{milliseconds}ms")
            else:
                rounded = round(remaining, 6)
                if rounded == int(rounded):
                    parts.append(f"{int(rounded)}s")
                else:
                    parts.append(f"{rounded}s")

        return sign + "".join(parts) if parts else "0s"
'''

_EXPORT = ""  # the class is exported via __init__.py; no module constant needed


def _build() -> Blueprint:
    return Blueprint(
        key="click-duration-param-type",
        title="Add a Duration parameter type to click.types",
        motivation=(
            "Command line tools constantly take time spans -- timeouts, retry "
            "delays, cache TTLs -- but click has no built-in way to accept a "
            "value like `1h30m`. Today every project hand-rolls the same regex "
            "in a callback. A first-class `Duration` type removes that boilerplate "
            "and gives consistent error messages."
        ),
        spec=[
            "Add a public `Duration` class to `click.types` that subclasses "
            "`ParamType`. It converts a time span into a number of seconds.",
            "A string value is a sequence of `<quantity><unit>` pairs separated "
            "by whitespace, e.g. `1h30m`, `3d`, `500ms`. Units are `ns`, "
            "`us`, `ms`, `s`, `m`, `h`, `d`, `w` (case-insensitive). Units may "
            "be written with or without a separating space, so both `1h30m` and "
            "`1h 30m` are accepted.",
            "Quantities may be integers or decimals and may be signed, e.g. "
            "`-1.5h`. Each unit scales its quantity: `ns`=1e-9, `us`=1e-6, "
            "`ms`=1e-3, `s`=1, `m`=60, `h`=3600, `d`=86400, `w`=604800.",
            "`Duration(default_unit=\"s\", allow_negative=True)` is the "
            "signature. `default_unit` is the unit applied to a quantity that "
            "has no unit suffix, so with the default a bare `90` converts to "
            "`90`. Constructing with an unknown `default_unit` raises `ValueError`.",
            "With `allow_negative=False`, a value whose total is negative fails "
            "validation with `BadParameter`; with `True` (the default) it is "
            "accepted and the result is negative.",
            "When the converted total is a whole number, return an `int`; "
            "otherwise return a `float`. So `1h30m` yields `5400` (int) while "
            "`1500ms` yields `1.5` (float).",
            "An empty or whitespace-only string fails validation with a "
            "`BadParameter`. An unknown unit suffix (for example `5x`) fails "
            "with a `BadParameter` that names the offending unit.",
            "Passing an actual number (int or float) is also accepted and is "
            "interpreted in `default_unit`; a boolean is not treated as a number.",
            "Expose the type at package level as `click.Duration` (the class).",
        ],
        notes=[
            "`ParamType.__call__` already routes through `convert`, so a "
            "correctly written `convert` makes `@click.option(..., type=Duration())` "
            "work without touching the parser.",
            "Keep the implementation dependency-free: the standard library and "
            "modules already imported by `src/click/types.py` are sufficient.",
            "Use `self.fail(...)` for invalid input rather than raising "
            "`BadParameter` directly, so click attaches the parameter and usage "
            "context the way its other types do.",
        ],
        edits=[
            Append(path=_TYPES, text=_DURATION_CODE),
            Replace(
                path=_INIT,
                start="from .types import UUID as UUID",
                end="from .types import UUID as UUID",
                new=(
                    "from .types import Duration as Duration\n"
                    "from .types import UUID as UUID"
                ),
            ),
        ],
        new_files=[],
        feature_tests=_FEATURE_TESTS,
        p2p_tests=[
            "tests/test_commands.py",
            "tests/test_options.py",
            "tests/test_types.py",
        ],
        difficulty="medium",
        tags=["param-types", "conversion", "new-type", "time"],
        expert_time_min=18.0,
        junior_time_min=55.0,
        variation_axis="new type conversion + canonical formatting",
    )


_FEATURE_TESTS = '''"""Feature tests for the ``Duration`` parameter type."""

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
'''


DURATION_PARAM_TYPE = _build()
__all__ = ["DURATION_PARAM_TYPE", "_EXPORT"]
