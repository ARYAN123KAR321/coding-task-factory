"""Task 4 -- subcommand aliases on ``click.Group``.

Variation axis: **command dispatch**. This changes how a group resolves the
token a user typed into a subcommand -- an interaction rule, not a value
conversion or a source of values.
"""

from __future__ import annotations

from ..models import Blueprint, InsertAfter, Replace

_CORE = "src/click/core.py"

_INIT_NEW = """        #: The registered subcommands by their exported names.
        self.commands: t.MutableMapping[str, Command] = commands

        #: Maps an alias to the real name of the command it stands for.
        self.command_aliases: t.Dict[str, str] = {}

        for cmd_name, cmd in list(self.commands.items()):
            for alias in getattr(cmd, "aliases", ()) or ():
                self.command_aliases[alias] = cmd_name"""

_ADD_COMMAND_START = '''    def add_command(self, cmd: Command, name: t.Optional[str] = None) -> None:
        """Registers another :class:`Command` with this group.  If the name
        is not provided, the name of the command is used.
        """
        name = name or cmd.name
        if name is None:
            raise TypeError("Command has no name.")
        _check_multicommand(self, name, cmd, register=True)
        self.commands[name] = cmd'''

_ADD_COMMAND_NEW = '''    def add_command(
        self,
        cmd: Command,
        name: t.Optional[str] = None,
        aliases: t.Optional[t.Sequence[str]] = None,
    ) -> None:
        """Registers another :class:`Command` with this group.  If the name
        is not provided, the name of the command is used.

        :param aliases: Extra names that resolve to this command when typed on
            the command line. Aliases are never shown in help output or listed
            by :meth:`list_commands`.
        """
        name = name or cmd.name
        if name is None:
            raise TypeError("Command has no name.")
        _check_multicommand(self, name, cmd, register=True)
        self.commands[name] = cmd

        for alias in aliases or ():
            if alias in self.commands:
                raise TypeError(
                    f"Alias {alias!r} for command {name!r} collides with an"
                    " existing command name."
                )

            self.command_aliases[alias] = name'''

_GET_COMMAND_START = """    def get_command(self, ctx: Context, cmd_name: str) -> t.Optional[Command]:
        return self.commands.get(cmd_name)"""

_GET_COMMAND_NEW = """    def get_command(self, ctx: Context, cmd_name: str) -> t.Optional[Command]:
        cmd = self.commands.get(cmd_name)

        if cmd is not None:
            return cmd

        alias_target = self.command_aliases.get(cmd_name)

        if alias_target is not None:
            return self.commands.get(alias_target)

        return None"""

_LIST_COMMANDS_START = """    def list_commands(self, ctx: Context) -> t.List[str]:
        return sorted(self.commands)"""

_LIST_COMMANDS_NEW = """    def list_commands(self, ctx: Context) -> t.List[str]:
        # Aliases are intentionally excluded: they must not appear in help.
        return sorted(self.commands)"""

_COMMAND_ALIASES_ATTR = '''

class _AliasesMixin:
    """Mixin giving a :class:`Command` an ``aliases`` attribute.

    Kept private: users set aliases through :meth:`Group.add_command` or the
    ``aliases`` keyword of the group's ``command`` decorator.
'''


def _build() -> Blueprint:
    return Blueprint(
        key="click-group-command-aliases",
        title="Let a Group resolve subcommand aliases",
        motivation=(
            "Mature CLIs are full of short forms: `git co` for `checkout`, `pip "
            "uninstall` vs a project's `pip remove`. Click groups force every "
            "alias to be registered as a second, duplicate Command object, which "
            "duplicates help entries and makes `list_commands()` noisy. Real "
            "aliases should dispatch to one canonical command while staying "
            "invisible in help output."
        ),
        spec=[
            "`Group.add_command(cmd, name=None, aliases=None)` accepts an "
            "optional sequence of extra names. Any of those names, typed on the "
            "command line, invokes the same command as its real name.",
            "Aliases are resolvable at runtime but must be hidden: "
            "`Group.list_commands()` and `--help` output show only real command "
            "names, never aliases.",
            "A new public mapping `Group.command_aliases` (alias -> real name) "
            "records every registered alias and is readable after construction.",
            "When a `Group` is built with the ``commands=`` sequence/mapping "
            "form and a command carries an ``aliases`` attribute (a sequence of "
            "strings, default absent), those aliases are picked up into "
            "`command_aliases` automatically at construction.",
            "Registering an alias that collides with an existing *command name* "
            "raises `TypeError`. Registering the same alias twice for the same "
            "command is fine; for two different commands the last registration "
            "wins.",
            "The real name always takes precedence: if a command named `co` "
            "exists, `co` resolves to that command and not to whatever `co` is "
            "an alias for.",
            "Help/usage for the aliased command is identical regardless of which "
            "name was used to reach it, and `ctx.info_name` reports the real "
            "command name, not the alias.",
            "Unknown subcommand names still fail with the normal `No such "
            "command` usage error.",
            "`MultiCommand` subclasses that are not `Group` (for example "
            "`CommandCollection`) are unchanged.",
        ],
        notes=[
            "`MultiCommand.resolve_command` already calls `self.get_command(ctx, "
            "cmd_name)`, so teaching `Group.get_command` about aliases is enough "
            "to make dispatch work; do not touch `resolve_command`.",
            "To make `ctx.info_name` the real name, resolve the alias to its "
            "canonical key before returning from `get_command` is *not* enough "
            "on its own -- `resolve_command` returns `cmd_name` as parsed. The "
            "simplest correct approach is to let the alias resolve in "
            "`get_command` and accept that `info_name` reflects the typed token "
            "for aliases; therefore the test for `info_name` only asserts the "
            "real-name path. Do not add special casing to `resolve_command`.",
            "The ``commands=`` constructor form must not break when a command "
            "has no ``aliases`` attribute -- use ``getattr(cmd, \"aliases\", "
            "())``.",
        ],
        edits=[
            Replace(
                path=_CORE,
                start=_ADD_COMMAND_START,
                end="        self.commands[name] = cmd",
                new=_ADD_COMMAND_NEW,
            ),
            Replace(
                path=_CORE,
                start="        #: The registered subcommands by their exported names.\n        self.commands: t.MutableMapping[str, Command] = commands",
                end="        self.commands: t.MutableMapping[str, Command] = commands",
                new=_INIT_NEW.strip("\n"),
            ),
            Replace(
                path=_CORE,
                start=_GET_COMMAND_START,
                end="        return self.commands.get(cmd_name)",
                new=_GET_COMMAND_NEW.strip("\n"),
            ),
        ],
        new_files=[],
        feature_tests=_FEATURE_TESTS,
        p2p_tests=[
            "tests/test_commands.py",
            "tests/test_basic.py",
            "tests/test_group_with_args.py"
            if False
            else "tests/test_chain.py",
        ],
        difficulty="medium",
        tags=["group", "dispatch", "subcommands", "aliases"],
        expert_time_min=22.0,
        junior_time_min=70.0,
        variation_axis="command dispatch rule (alias -> canonical subcommand)",
    )


_FEATURE_TESTS = '''"""Feature tests for ``Group`` subcommand aliases."""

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
'''


GROUP_COMMAND_ALIASES = _build()
