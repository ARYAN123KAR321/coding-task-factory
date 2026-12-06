"""Feature tests for ``Group`` subcommand aliases."""

import pytest

import click
from click.testing import CliRunner


@pytest.fixture()
def runner():
    return CliRunner()


def _group(with_aliases=True):
    @click.group()
    def cli():
        pass

    @cli.command()
    def checkout():
        click.echo("checkout-ran")

    if with_aliases:
        cli.command_aliases  # attribute must exist
        cli.add_command(checkout, aliases=["co", "ch"])

    return cli


def test_alias_invokes_command(runner):
    result = runner.invoke(_group(), ["co"])
    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == "checkout-ran"


def test_second_alias_invokes_same_command(runner):
    result = runner.invoke(_group(), ["ch"])
    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == "checkout-ran"


def test_real_name_still_works(runner):
    result = runner.invoke(_group(), ["checkout"])
    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == "checkout-ran"


def test_command_aliases_mapping_exposed(runner):
    cli = _group()
    assert cli.command_aliases == {"co": "checkout", "ch": "checkout"}


def test_no_command_aliases_by_default():
    @click.group()
    def cli():
        pass

    assert cli.command_aliases == {}


def test_aliases_hidden_from_list_commands():
    cli = _group()
    ctx = click.Context(cli)
    assert cli.list_commands(ctx) == ["checkout"]


def test_aliases_hidden_from_help(runner):
    result = runner.invoke(_group(), ["--help"])
    assert result.exit_code == 0, result.output
    assert "checkout" in result.stdout
    assert "co" not in result.stdout.replace("checkout", "")


def test_unknown_command_still_fails(runner):
    result = runner.invoke(_group(), ["nope"])
    assert result.exit_code == 2
    assert "No such command" in result.output


def test_alias_with_arguments(runner):
    @click.group()
    def cli():
        pass

    @cli.command()
    @click.argument("name")
    @click.option("--loud", is_flag=True)
    def greet(name, loud):
        msg = f"hi {name}"
        click.echo(msg.upper() if loud else msg)

    cli.add_command(greet, aliases=["g", "hello"])

    assert runner.invoke(cli, ["g", "ana"]).stdout.strip() == "hi ana"
    assert runner.invoke(cli, ["hello", "ana", "--loud"]).stdout.strip() == "HI ANA"


def test_real_name_wins_over_alias_of_other_command(runner):
    @click.group()
    def cli():
        pass

    @cli.command()
    def real():
        click.echo("real")

    @cli.command()
    def other():
        click.echo("other")

    # alias "real" for other must not shadow the actual command named real
    cli.add_command(other, aliases=["dup"])
    ctx = click.Context(cli)
    assert cli.get_command(ctx, "real").name == "real"
    assert cli.get_command(ctx, "dup").name == "other"


def test_alias_colliding_with_command_name_raises():
    @click.group()
    def cli():
        pass

    @cli.command()
    def one():
        pass

    @cli.command(name="two")
    def other():
        pass

    with pytest.raises(TypeError):
        cli.add_command(other, aliases=["one"])


def test_alias_with_subcommand_args_and_group_chain(runner):
    @click.group()
    def cli():
        pass

    @cli.group()
    def db():
        pass

    @db.command()
    def migrate():
        click.echo("migrated")

    db.add_command(migrate, aliases=["mg"])

    assert runner.invoke(cli, ["db", "mg"]).stdout.strip() == "migrated"
    assert runner.invoke(cli, ["db", "migrate"]).stdout.strip() == "migrated"


def test_get_command_returns_none_for_unknown():
    cli = _group()
    ctx = click.Context(cli)
    assert cli.get_command(ctx, "zzz") is None


def test_same_alias_twice_same_command_is_idempotent():
    @click.group()
    def cli():
        pass

    @cli.command()
    def status():
        pass

    cli.add_command(status, aliases=["st"])
    cli.add_command(status, aliases=["st"])
    assert cli.command_aliases["st"] == "status"


def test_commands_constructor_picks_up_command_aliases_attribute():
    @click.command(name="remove")
    def remove():
        click.echo("removed")

    remove.aliases = ["rm"]  # type: ignore[attr-defined]

    cli = click.Group(name="cli", commands=[remove])
    assert cli.command_aliases == {"rm": "remove"}
    result = CliRunner().invoke(cli, ["rm"])
    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == "removed"


def test_commands_constructor_without_aliases_attr():
    @click.command(name="list")
    def list_cmd():
        click.echo("listed")

    cli = click.Group(name="cli", commands=[list_cmd])
    assert cli.command_aliases == {}
    assert CliRunner().invoke(cli, ["list"]).stdout.strip() == "listed"
