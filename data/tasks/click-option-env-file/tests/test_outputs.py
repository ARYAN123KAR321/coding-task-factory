"""Feature tests for the ``env_file`` option argument."""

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
    path = envfile("APP_HOST=file.example\n")
    result = runner.invoke(_cmd(env_file=path), [])
    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == "file.example"


def test_environment_variable_wins_over_env_file(runner, envfile):
    path = envfile("APP_HOST=file.example\n")
    result = runner.invoke(_cmd(env_file=path), [], env={"APP_HOST": "env.example"})
    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == "env.example"


def test_command_line_wins_over_everything(runner, envfile):
    path = envfile("APP_HOST=file.example\n")
    result = runner.invoke(
        _cmd(env_file=path),
        ["--host", "cli.example"],
        env={"APP_HOST": "env.example"},
    )
    assert result.stdout.strip() == "cli.example"


def test_default_used_when_absent_everywhere(runner, envfile):
    path = envfile("OTHER=value\n")
    result = runner.invoke(_cmd(env_file=path), [])
    assert result.stdout.strip() == "localhost"


def test_value_is_type_converted(runner, envfile):
    path = envfile("COUNT=42\n")

    @click.command()
    @click.option("--count", envvar="COUNT", type=int, default=0, env_file=path)
    def cmd(count):
        click.echo(f"{count}:{type(count).__name__}")

    result = runner.invoke(cmd, [])
    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == "42:int"


def test_quoted_values_are_unquoted(runner, envfile):
    path = envfile('A="double"\nB=\'single\'\nC=  spaced  \n')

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
    path = envfile("# a comment\n\nexport APP_HOST=exported\n\n")
    result = runner.invoke(_cmd(env_file=path), [])
    assert result.stdout.strip() == "exported"


def test_line_without_equals_is_ignored(runner, envfile):
    path = envfile("GARBAGE\nAPP_HOST=ok\n")
    result = runner.invoke(_cmd(env_file=path), [])
    assert result.stdout.strip() == "ok"


def test_first_matching_envvar_name_is_used(runner, envfile):
    path = envfile("SECOND=fromsecond\nTHIRD=fromthird\n")
    result = runner.invoke(_cmd(envvar=["FIRST", "THIRD", "SECOND"], env_file=path), [])
    assert result.stdout.strip() == "fromthird"


def test_missing_file_is_not_an_error(runner, tmp_path):
    missing = str(tmp_path / "nope.env")
    result = runner.invoke(_cmd(env_file=missing), [])
    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == "localhost"


def test_empty_entry_falls_back_to_default(runner, envfile):
    path = envfile("APP_HOST=\n")
    result = runner.invoke(_cmd(env_file=path), [])
    assert result.stdout.strip() == "localhost"


def test_single_value_for_multiple_option(runner, envfile):
    path = envfile("TAGS=solo\n")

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
    path = envfile("APP_HOST=decorated\n")

    @click.command()
    @click.option("--host", envvar="APP_HOST", env_file=path)
    def cmd(host):
        click.echo(host)

    result = runner.invoke(cmd, [])
    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == "decorated"
