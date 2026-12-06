"""Task 2 -- an ``env_file`` option that loads defaults from a dotenv file.

Variation axis: **value-source precedence**. The agent must add a new layer to
click's value resolution order (commandline > env > env-file > default) and
implement its parser. This is about *where a value comes from*, not *what it
means*, so it is a different axis from Task 1.
"""

from __future__ import annotations

from ..models import Append, Blueprint, InsertAfter, Replace

_CORE = "src/click/core.py"

# Module-level parser, appended to core.py. Defined at import time and called at
# runtime, so placement at the bottom of the module is safe.
#
# NOTE: raw string. The generated code contains a `"` inside a double-quoted
# context; a non-raw string would let Python swallow the backslash.
_PARSE_HELPER = r'''

def _parse_env_file(path):
    """Read a shell-style ``KEY=value`` file into a dictionary.

    Blank lines and ``#`` comments are ignored, an optional leading ``export``
    prefix is dropped, the first ``=`` splits key from value, and a surrounding
    matching quote pair is removed from the value.
    """
    values = {}

    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()

            if not line or line.startswith("#"):
                continue

            if line.startswith("export "):
                line = line[len("export ") :].lstrip()

            if "=" not in line:
                continue

            key, _, value = line.partition("=")
            key = key.strip()

            if not key:
                continue

            value = value.strip()

            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]

            values[key] = value

    return values
'''

# Tail of Option.resolve_envvar_value: keep the auto-envvar lookup, then consult
# the env file before giving up.
_RESOLVE_START = """        if (
            self.allow_from_autoenv
            and ctx.auto_envvar_prefix is not None
            and self.name is not None
        ):
            envvar = f"{ctx.auto_envvar_prefix}_{self.name.upper()}"
            rv = os.environ.get(envvar)

            if rv:
                return rv

        return None"""

_RESOLVE_NEW = """        if (
            self.allow_from_autoenv
            and ctx.auto_envvar_prefix is not None
            and self.name is not None
        ):
            envvar = f"{ctx.auto_envvar_prefix}_{self.name.upper()}"
            rv = os.environ.get(envvar)

            if rv:
                return rv

        if self.env_file is not None:
            try:
                file_values = _parse_env_file(self.env_file)
            except OSError:
                file_values = {}

            names = self.envvar

            if isinstance(names, str):
                names = [names]

            for name in names or ():
                file_value = file_values.get(name)

                if file_value:
                    return file_value

        return None"""


def _build() -> Blueprint:
    return Blueprint(
        key="click-option-env-file",
        title="Let options load a fallback value from an env file",
        motivation=(
            "Twelve-factor CLIs read configuration from the environment, but "
            "real projects also ship a `.env` file for local development. Today "
            "every tool re-implements dotenv loading before it ever reaches "
            "click. Adding an `env_file` argument lets an option pick its value "
            "up from a file using the same `envvar` name, with predictable "
            "precedence."
        ),
        spec=[
            "Add a new keyword argument `env_file` to `click.Option` (default "
            "`None`). Because `@click.option` forwards unknown keyword "
            "arguments to the `Option` constructor, "
            "`@click.option(\"--host\", envvar=\"HOST\", env_file=\".env\")` must "
            "work without any change to the decorator.",
            "When the option gets no value on the command line and no matching "
            "environment variable is set, the file named by `env_file` is read "
            "and the entry whose key equals the option's `envvar` name becomes "
            "the value.",
            "Precedence is strictly command line > real environment variable > "
            "`env_file` entry > the option's `default`.",
            "A value taken from the env file must still be converted by the "
            "option's `type`, exactly like an environment-sourced value "
            "(including `multiple`/`nargs` splitting).",
            "`envvar` may be a list; the first name that is present in the file "
            "is used, checked in the given order.",
            "The file is parsed as shell-style `KEY=value` lines: blank lines "
            "and lines starting with `#` are skipped; an optional leading "
            "`export ` prefix is ignored; everything after the first `=` is the "
            "value; a surrounding matching pair of single or double quotes is "
            "stripped; an unquoted value is whitespace-trimmed; a line with no "
            "`=` is ignored.",
            "A missing or unreadable `env_file` is not an error: the option "
            "behaves as if `env_file` were not passed. A key that maps to an "
            "empty string counts as not set.",
            "Passing `env_file` without `envvar` raises `TypeError` at "
            "construction. Passing `env_file` together with a flag "
            "(`is_flag=True`) raises `TypeError`.",
            "`click.Argument` must not gain this feature; constructing one with "
            "`env_file` raises `TypeError`.",
        ],
        notes=[
            "`Option.resolve_envvar_value` is the natural seam -- it already "
            "unifies the explicit `envvar` names with the auto-envvar prefix, "
            "and `Option.value_from_envvar` (which performs the `multiple` / "
            "`nargs` splitting) calls it, so returning the file entry from "
            "`resolve_envvar_value` makes splitting work for free.",
            "Because a non-`None` `value_from_envvar` result is reported as "
            "`ParameterSource.ENVIRONMENT`, an env-file value shows up as "
            "ENVIRONMENT rather than DEFAULT. That is acceptable; tests assert "
            "the resulting value, not the source.",
            "Standard library only; do not add a dependency.",
        ],
        edits=[
            InsertAfter(
                path=_CORE,
                anchor="        show_envvar: bool = False,",
                new=(
                    "\n        env_file: t.Union[str, \"os.PathLike[str]\","
                    " None] = None,"
                ),
            ),
            InsertAfter(
                path=_CORE,
                anchor="        self.show_envvar = show_envvar",
                new=(
                    "\n\n        self.env_file = env_file\n\n"
                    "        if __debug__ and env_file is not None:\n"
                    "            if self.envvar is None:\n"
                    "                raise TypeError(\n"
                    "                    \"'env_file' requires 'envvar' to be"
                    " set.\"\n"
                    "                )\n\n"
                    "            if self.is_flag:\n"
                    "                raise TypeError(\n"
                    "                    \"'env_file' is not valid for flags.\""
                    "\n"
                    "                )\n"
                ),
            ),
            Replace(
                path=_CORE,
                start=_RESOLVE_START,
                end="        return None",
                new=_RESOLVE_NEW,
            ),
            Append(path=_CORE, text=_PARSE_HELPER),
        ],
        new_files=[],
        feature_tests=_FEATURE_TESTS,
        p2p_tests=[
            "tests/test_options.py",
            "tests/test_basic.py",
            "tests/test_decorators.py",
        ],
        difficulty="hard",
        tags=["options", "configuration", "env", "precedence", "decorator"],
        expert_time_min=30.0,
        junior_time_min=90.0,
        variation_axis="value-source precedence + a new file input format",
    )


_FEATURE_TESTS = '''"""Feature tests for the ``env_file`` option argument."""

import pytest

import click
from click.testing import CliRunner


@pytest.fixture()
def runner():
    return CliRunner()


@pytest.fixture()
def envfile(tmp_path):
    counter = {"n": 0}

    def write(text):
        counter["n"] += 1
        path = tmp_path / f".env.{counter['n']}"
        path.write_text(text, encoding="utf-8")
        return str(path)

    return write


def _cmd(envvar="APP_HOST", **kwargs):
    @click.command()
    @click.option("--host", envvar=envvar, default="localhost", **kwargs)
    def cmd(host):
        click.echo(host)

    return cmd


def test_value_loaded_from_env_file(runner, envfile):
    path = envfile("APP_HOST=file.example\\n")
    result = runner.invoke(_cmd(env_file=path), [])
    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == "file.example"


def test_environment_variable_wins_over_env_file(runner, envfile):
    path = envfile("APP_HOST=file.example\\n")
    result = runner.invoke(_cmd(env_file=path), [], env={"APP_HOST": "env.example"})
    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == "env.example"


def test_command_line_wins_over_everything(runner, envfile):
    path = envfile("APP_HOST=file.example\\n")
    result = runner.invoke(
        _cmd(env_file=path),
        ["--host", "cli.example"],
        env={"APP_HOST": "env.example"},
    )
    assert result.stdout.strip() == "cli.example"


def test_default_used_when_absent_everywhere(runner, envfile):
    path = envfile("OTHER=value\\n")
    result = runner.invoke(_cmd(env_file=path), [])
    assert result.stdout.strip() == "localhost"


def test_value_is_type_converted(runner, envfile):
    path = envfile("COUNT=42\\n")

    @click.command()
    @click.option("--count", envvar="COUNT", type=int, default=0, env_file=path)
    def cmd(count):
        click.echo(f"{count}:{type(count).__name__}")

    result = runner.invoke(cmd, [])
    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == "42:int"


def test_quoted_values_are_unquoted(runner, envfile):
    path = envfile('A="double"\\nB=\\'single\\'\\nC=  spaced  \\n')

    @click.command()
    @click.option("--a", envvar="A", env_file=path)
    @click.option("--b", envvar="B", env_file=path)
    @click.option("--c", envvar="C", env_file=path)
    def cmd(a, b, c):
        click.echo(f"[{a}][{b}][{c}]")

    result = runner.invoke(cmd, [])
    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == "[double][single][spaced]"


def test_comments_blank_lines_and_export_are_handled(runner, envfile):
    path = envfile("# a comment\\n\\nexport APP_HOST=exported\\n\\n")
    result = runner.invoke(_cmd(env_file=path), [])
    assert result.stdout.strip() == "exported"


def test_line_without_equals_is_ignored(runner, envfile):
    path = envfile("GARBAGE\\nAPP_HOST=ok\\n")
    result = runner.invoke(_cmd(env_file=path), [])
    assert result.stdout.strip() == "ok"


def test_first_matching_envvar_name_is_used(runner, envfile):
    path = envfile("SECOND=fromsecond\\nTHIRD=fromthird\\n")
    result = runner.invoke(_cmd(envvar=["FIRST", "THIRD", "SECOND"], env_file=path), [])
    assert result.stdout.strip() == "fromthird"


def test_missing_file_is_not_an_error(runner, tmp_path):
    missing = str(tmp_path / "nope.env")
    result = runner.invoke(_cmd(env_file=missing), [])
    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == "localhost"


def test_empty_entry_falls_back_to_default(runner, envfile):
    path = envfile("APP_HOST=\\n")
    result = runner.invoke(_cmd(env_file=path), [])
    assert result.stdout.strip() == "localhost"


def test_single_value_for_multiple_option(runner, envfile):
    path = envfile("TAGS=solo\\n")

    @click.command()
    @click.option("--tag", "tags", envvar="TAGS", multiple=True, env_file=path)
    def cmd(tags):
        click.echo(",".join(tags))

    result = runner.invoke(cmd, [])
    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == "solo"


def test_requires_envvar():
    with pytest.raises(TypeError):
        click.Option(["--x"], env_file=".env")


def test_rejected_for_flags():
    with pytest.raises(TypeError):
        click.Option(["--x/--no-x"], envvar="X", env_file=".env", is_flag=True)


def test_arguments_do_not_get_the_feature():
    with pytest.raises(TypeError):
        click.Argument(["x"], env_file=".env")


def test_attribute_exposed_on_option():
    opt = click.Option(["--host"], envvar="APP_HOST", env_file="/tmp/x.env")
    assert opt.env_file == "/tmp/x.env"


def test_decorator_forwards_env_file(runner, envfile):
    path = envfile("APP_HOST=decorated\\n")

    @click.command()
    @click.option("--host", envvar="APP_HOST", env_file=path)
    def cmd(host):
        click.echo(host)

    result = runner.invoke(cmd, [])
    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == "decorated"
'''


ENV_FILE_OPTION = _build()
