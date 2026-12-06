"""Feature tests for the ``max_retries`` argument of ``click.prompt``."""

import pytest

import click
import click.termui
from click.testing import CliRunner


@pytest.fixture()
def runner():
    return CliRunner()


@pytest.fixture()
def prompt_feed():
    """Drive ``click.prompt`` with a scripted input stream.

    Replaces the module-level prompt function (which ``prompt`` resolves in the
    ``termui`` module at call time) so each call returns the next scripted
    value. Each call to ``feed`` is independent and starts from the first
    scripted value.
    """
    original_visible = click.termui.visible_prompt_func
    original_hidden = click.termui.hidden_prompt_func

    def feed(values, hidden=False):
        iterator = iter(values)

        def fake(_prompt=""):
            return next(iterator)

        if hidden:
            click.termui.hidden_prompt_func = fake
        else:
            click.termui.visible_prompt_func = fake

    try:
        yield feed
    finally:
        click.termui.visible_prompt_func = original_visible
        click.termui.hidden_prompt_func = original_hidden


def test_default_is_unlimited(runner):
    @click.command()
    def cmd():
        value = click.prompt("Give me a number", type=int)
        click.echo(f"got {value}")

    result = runner.invoke(cmd, input="bad\nalsobad\nthird\n42\n")
    assert result.exit_code == 0, result.output
    assert "got 42" in result.stdout


def test_valid_first_try_never_aborts(prompt_feed):
    prompt_feed(["7"])
    assert click.prompt("n", type=int) == 7
    prompt_feed(["7"])
    assert click.prompt("n", type=int, max_retries=1) == 7


def test_exhausting_retries_raises_abort(prompt_feed):
    prompt_feed(["bad", "bad"])
    with pytest.raises(click.Abort):
        click.prompt("n", type=int, max_retries=2)


def test_stops_reading_at_the_limit(prompt_feed):
    prompt_feed(["bad", "bad", "SHOULD_NOT_BE_READ"])
    with pytest.raises(click.Abort):
        click.prompt("n", type=int, max_retries=2)


def test_zero_retries_aborts_on_first_invalid(prompt_feed):
    prompt_feed(["bad"])
    with pytest.raises(click.Abort):
        click.prompt("n", type=int, max_retries=0)


def test_one_invalid_then_valid_succeeds(prompt_feed):
    prompt_feed(["bad", "9"])
    assert click.prompt("n", type=int, max_retries=2) == 9


def test_empty_input_with_default_is_not_a_retry(prompt_feed):
    # An empty input falls back to the default and ends the prompt. Because
    # that is not a conversion failure, it does not count against
    # ``max_retries`` -- so it still succeeds even with a zero retry budget,
    # where any genuinely invalid input would abort.
    prompt_feed([""])
    assert click.prompt("n", default=3, type=int, max_retries=0) == 3


def test_choice_type_counts_invalid_as_retry(prompt_feed):
    prompt_feed(["ruby", "python"])
    assert click.prompt("lang", type=click.Choice(["python"]), max_retries=3) == "python"


def test_none_explicitly_means_unlimited(prompt_feed):
    prompt_feed(["a", "b", "c", "5"])
    assert click.prompt("n", type=int, max_retries=None) == 5


def test_string_value_never_fails_conversion(prompt_feed):
    prompt_feed(["anything"])
    assert click.prompt("free text", max_retries=1) == "anything"


def test_abort_maps_to_exit_code_one(runner):
    @click.command()
    def cmd():
        value = click.prompt("number", type=int, max_retries=1)
        click.echo(f"got {value}")

    result = runner.invoke(cmd, input="oops\nnope\n")
    assert result.exit_code == 1, result.output
    assert "got" not in result.stdout
