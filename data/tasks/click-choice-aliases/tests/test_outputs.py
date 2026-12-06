"""Feature tests for ``Choice`` aliases."""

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
