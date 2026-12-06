"""Task 3 -- alternative spellings (aliases) for ``Choice`` options.

Variation axis: **matching semantics of an existing type**. Unlike Task 1 (a new
type) this changes how an *existing* type decides what counts as a match, and it
introduces a reverse mapping (canonical value out, never the alias).
"""

from __future__ import annotations

from ..models import Blueprint, InsertAfter, Replace

_TYPES = "src/click/types.py"

_INIT_NEW = '''    def __init__(
        self,
        choices: t.Sequence[str],
        case_sensitive: bool = True,
        aliases: t.Optional[t.Mapping[str, t.Union[str, t.Sequence[str]]]] = None,
    ) -> None:
        self.choices = choices
        self.case_sensitive = case_sensitive

        normalized: t.Dict[str, t.Tuple[str, ...]] = {}

        for alias, target in (aliases or {}).items():
            if isinstance(target, str):
                targets: t.Tuple[str, ...] = (target,)
            else:
                targets = tuple(target)

            if not any(choice in choices for choice in targets):
                raise ValueError(
                    f"Alias {alias!r} does not map to any declared choice."
                )

            normalized[alias] = targets

        self.aliases: t.Dict[str, t.Tuple[str, ...]] = normalized'''

_LOOKUP_START = """        if not self.case_sensitive:
            normed_value = normed_value.casefold()
            normed_choices = {
                normed_choice.casefold(): original
                for normed_choice, original in normed_choices.items()
            }

        if normed_value in normed_choices:
            return normed_choices[normed_value]"""

_LOOKUP_NEW = """        if not self.case_sensitive:
            normed_value = normed_value.casefold()
            normed_choices = {
                normed_choice.casefold(): original
                for normed_choice, original in normed_choices.items()
            }

        if normed_value in normed_choices:
            return normed_choices[normed_value]

        alias_hit = self._match_alias(normed_value, ctx)

        if alias_hit is not None:
            return alias_hit"""

_ALIAS_METHOD = '''
    def _match_alias(self, normed_value: t.Any, ctx: t.Optional["Context"]) -> t.Optional[str]:
        """Resolve an alias to a canonical choice, or ``None``.

        The alias key is normalised with the same rules as a plain choice --
        ``token_normalize_func`` first, then casefolding when
        ``case_sensitive`` is false -- so aliases match exactly the way the
        values they stand for would. When an alias maps to several choices the
        first one that is actually declared wins.
        """
        if not self.aliases:
            return None

        for alias, targets in self.aliases.items():
            key = alias

            if ctx is not None and ctx.token_normalize_func is not None:
                key = ctx.token_normalize_func(alias)

            if not self.case_sensitive:
                key = str(key).casefold()

            if key == normed_value:
                for canonical in targets:
                    if canonical in self.choices:
                        return canonical

                return None

        return None'''


def _build() -> Blueprint:
    return Blueprint(
        key="click-choice-aliases",
        title="Support aliases for Choice values",
        motivation=(
            "Real CLIs accumulate spellings: users type `py`, `python3` or "
            "`python` and mean the same runtime, and `-v` style short forms are "
            "common for enum-ish options. `Choice` today rejects anything that is "
            "not an exact declared value, so every project repeats the alias in "
            "its choices list -- which then leaks `py` into help text and error "
            "messages. Aliases let a CLI accept extra spellings while the stored "
            "value is always the canonical one."
        ),
        spec=[
            "Extend `click.Choice` with a third constructor argument `aliases`, "
            "a mapping from an accepted alternate spelling to the canonical "
            "choice it stands for: `Choice([\"python\", \"pypy\"], "
            "aliases={\"py\": \"python\", \"3\": [\"python\", \"pypy\"]})`. A "
            "value may be a single string or a sequence of strings.",
            "When a supplied value is not a declared choice, it is compared "
            "against the alias keys; on a hit, `convert` returns the canonical "
            "choice, never the alias.",
            "When an alias maps to a sequence, the first entry that is a "
            "declared choice is returned, so `\"3\"` above yields `\"python\"`.",
            "Alias matching follows the same normalisation as plain choices: "
            "`ctx.token_normalize_func` is applied first, and when "
            "`case_sensitive=False` the comparison is case-insensitive "
            "(so `PY` matches the `py` alias). When `case_sensitive=True` the "
            "alias must match exactly.",
            "An alias key that maps to a value not present in `choices` raises "
            "`ValueError` at construction time.",
            "Declaring an alias does not add it to `choices`: help metavars, "
            "`get_missing_message`, and the error message for a bad value must "
            "still mention only the declared choices.",
            "A value that matches neither a choice nor an alias keeps failing "
            "with the existing `BadParameter` behaviour.",
            "The declared aliases must be readable as the `aliases` attribute, "
            "mapping each alias to a tuple of its canonical targets.",
            "Tab completion is unchanged: only declared choices are offered.",
        ],
        notes=[
            "`Choice.convert` already builds a normalised lookup dict; the alias "
            "check belongs after that dict lookup misses, so exact matches stay "
            "cheapest and existing behaviour is untouched when `aliases` is not "
            "used.",
            "Keep the canonical-value guarantee absolute: no code path may "
            "return an alias string.",
        ],
        edits=[
            Replace(
                path=_TYPES,
                start="    def __init__(self, choices: t.Sequence[str], case_sensitive: bool = True) -> None:",
                end="        self.case_sensitive = case_sensitive",
                new=_INIT_NEW.strip("\n"),
            ),
            Replace(
                path=_TYPES,
                start=_LOOKUP_START,
                end="            return normed_choices[normed_value]",
                new=_LOOKUP_NEW.strip("\n"),
            ),
            InsertAfter(
                path=_TYPES,
                anchor='        return f"Choice({list(self.choices)})"',
                new=_ALIAS_METHOD.rstrip("\n"),
            ),
        ],
        new_files=[],
        feature_tests=_FEATURE_TESTS,
        p2p_tests=[
            "tests/test_types.py",
            "tests/test_options.py",
            "tests/test_commands.py",
        ],
        difficulty="medium",
        tags=["param-types", "choice", "aliases", "normalisation"],
        expert_time_min=20.0,
        junior_time_min=60.0,
        variation_axis="matching semantics of an existing type (alias -> canonical)",
    )


_FEATURE_TESTS = '''"""Feature tests for ``Choice`` aliases."""

import pytest

import click
from click.testing import CliRunner


@pytest.fixture()
def runner():
    return CliRunner()


def _cmd(type_):
    @click.command()
    @click.option("--lang", type=type_, default=None)
    def cmd(lang):
        click.echo(repr(lang))

    return cmd


def test_single_alias_resolves_to_canonical():
    type_ = click.Choice(["python", "pypy"], aliases={"py": "python"})
    assert type_("py", None, None) == "python"


def test_alias_maps_to_first_declared_choice():
    type_ = click.Choice(
        ["python", "pypy"], aliases={"3": ["python", "pypy"]}
    )
    assert type_("3", None, None) == "python"

    type_2 = click.Choice(["pypy"], aliases={"3": ["python", "pypy"]})
    assert type_2("3", None, None) == "pypy"


def test_canonical_value_still_works():
    type_ = click.Choice(["python", "pypy"], aliases={"py": "python"})
    assert type_("python", None, None) == "python"
    assert type_("pypy", None, None) == "pypy"


def test_alias_never_returned():
    type_ = click.Choice(["python", "pypy"], aliases={"py": "python"})
    for value in ("py", "python"):
        assert type_(value, None, None) == "python"


def test_alias_stored_as_attribute():
    type_ = click.Choice(["python", "pypy"], aliases={"py": "python"})
    assert type_.aliases == {"py": ("python",)}


def test_unknown_value_still_fails():
    type_ = click.Choice(["python", "pypy"], aliases={"py": "python"})
    with pytest.raises(click.BadParameter):
        type_("ruby", None, None)


def test_case_sensitive_alias_by_default():
    type_ = click.Choice(["python", "pypy"], aliases={"py": "python"})
    with pytest.raises(click.BadParameter):
        type_("PY", None, None)


def test_case_insensitive_alias():
    type_ = click.Choice(
        ["python", "pypy"], aliases={"py": "python"}, case_sensitive=False
    )
    assert type_("PY", None, None) == "python"
    assert type_("Py", None, None) == "python"


def test_alias_key_with_uppercase_is_matched_case_insensitively():
    # The alias key itself contains capitals and the input does not collide
    # with any declared choice after casefolding, so the alias lookup must
    # casefold the *key* as well as the input.
    type_ = click.Choice(
        ["python", "pypy"], aliases={"PY": "python"}, case_sensitive=False
    )
    assert type_("py", None, None) == "python"
    assert type_("Py", None, None) == "python"


def test_alias_key_with_uppercase_respected_when_sensitive():
    type_ = click.Choice(
        ["python", "pypy"], aliases={"PyTHON": "python"}, case_sensitive=True
    )
    # Only the exact alias spelling matches.
    assert type_("PyTHON", None, None) == "python"
    with pytest.raises(click.BadParameter):
        type_("PYTHON", None, None)


def test_invalid_alias_target_raises_value_error():
    with pytest.raises(ValueError):
        click.Choice(["python"], aliases={"py": "ruby"})

    with pytest.raises(ValueError):
        click.Choice(["python"], aliases={"py": ["ruby", "perl"]})


def test_aliases_not_added_to_choices_in_error_message(runner):
    type_ = click.Choice(["python", "pypy"], aliases={"py": "python"})
    result = runner.invoke(_cmd(type_), ["--lang", "ruby"])
    assert result.exit_code == 2
    assert "python" in result.output
    assert "pypy" in result.output
    assert "is not one of" in result.output


def test_alias_not_shown_in_help_metavar(runner):
    type_ = click.Choice(["python", "pypy"], aliases={"py": "python"})

    @click.command()
    @click.option("--lang", type=type_, help="Language.")
    def cmd(lang):
        pass

    result = runner.invoke(cmd, ["--help"])
    assert result.exit_code == 0
    assert "[python|pypy]" in result.stdout
    assert "py|" not in result.stdout


def test_option_accepts_alias_on_command_line(runner):
    type_ = click.Choice(["python", "pypy"], aliases={"py": "python"})
    result = runner.invoke(_cmd(type_), ["--lang", "py"])
    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == "'python'"


def test_token_normalize_func_applies_to_alias():
    @click.command(context_settings={"token_normalize_func": str.lower})
    @click.option("--lang", type=click.Choice(["Python"], aliases={"Py": "python".title()}))
    def cmd(lang):
        click.echo(lang)

    result = CliRunner().invoke(cmd, ["--lang", "py"])
    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == "Python"


def test_aliases_attribute_stored():
    type_ = click.Choice(["python", "pypy"], aliases={"py": "python"})
    assert type_.aliases == {"py": ("python",)}
    # A no-alias Choice keeps an empty mapping so downstream code can rely on
    # the attribute always being present.
    assert click.Choice(["a"]).aliases == {}


def test_no_aliases_behaves_exactly_as_before():
    type_ = click.Choice(["a", "b"])
    assert type_("a", None, None) == "a"
    assert type_.aliases == {}
    with pytest.raises(click.BadParameter):
        type_("c", None, None)


def test_shell_complete_unaffected():
    from click.shell_completion import CompletionItem

    type_ = click.Choice(["python", "pypy"], aliases={"py": "python"})
    items = type_.shell_complete(None, None, "p")
    names = [i.value for i in items]
    assert names == ["python", "pypy"]


def test_nargs_tuple_of_choices_with_alias():
    @click.command()
    @click.option(
        "--pair",
        nargs=2,
        type=click.Choice(["on", "off"], aliases={"1": "on", "0": "off"}),
    )
    def cmd(pair):
        click.echo(",".join(pair))

    result = CliRunner().invoke(cmd, ["--pair", "1", "0"])
    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == "on,off"
'''


CHOICE_ALIASES = _build()
