"""Task 5 -- a retry ceiling for ``click.prompt``.

Variation axis: **interactive error-handling policy**. Nothing here changes what
a value *means*, where it *comes from*, or how a command is *dispatched*; it
changes what happens when a human keeps entering bad input. That makes it the
most behaviourally distant task from the other four.
"""

from __future__ import annotations

from ..models import Blueprint, InsertAfter, Replace

_TERMUI = "src/click/termui.py"

_SIG_START = """    err: bool = False,
    show_choices: bool = True,
) -> t.Any:"""

_SIG_NEW = """    err: bool = False,
    show_choices: bool = True,
    max_retries: t.Optional[int] = None,
) -> t.Any:"""

_DOC_ANCHOR = """    :param show_choices: Show or hide choices if the passed type is a Choice.
                         For example if type is a Choice of either day or week,
                         show_choices is true and text is "Group by" then the
                         prompt will be "Group by (day, week): ".
"""

_DOC_NEW = """    :param show_choices: Show or hide choices if the passed type is a Choice.
                         For example if type is a Choice of either day or week,
                         show_choices is true and text is "Group by" then the
                         prompt will be "Group by (day, week): ".
    :param max_retries: Maximum number of invalid inputs to tolerate before
        giving up and raising :exc:`Abort`. ``None`` (the default) prompts
        forever, which is the historical behaviour. Only conversion/validation
        failures count; an empty input that falls back to ``default`` is not a
        retry.
"""

_LOOP_START = """    while True:
        while True:
            value = prompt_func(prompt)
            if value:
                break
            elif default is not None:
                value = default
                break
        try:
            result = value_proc(value)
        except UsageError as e:
            if hide_input:
                echo(_("Error: The value you entered was invalid."), err=err)
            else:
                echo(_("Error: {e.message}").format(e=e), err=err)
            continue"""

_LOOP_NEW = """    retries = 0

    while True:
        while True:
            value = prompt_func(prompt)
            if value:
                break
            elif default is not None:
                value = default
                break
        try:
            result = value_proc(value)
        except UsageError as e:
            if hide_input:
                echo(_("Error: The value you entered was invalid."), err=err)
            else:
                echo(_("Error: {e.message}").format(e=e), err=err)

            retries += 1

            if max_retries is not None and retries >= max_retries:
                raise Abort()

            continue"""


def _build() -> Blueprint:
    return Blueprint(
        key="click-prompt-max-retries",
        title="Add a retry limit to click.prompt",
        motivation=(
            "`click.prompt` re-asks forever when the input never converts. That "
            "is fine interactively, but it hangs unattended runs: a CI job, a "
            "`curl | sh` installer, or a pipeline with a closed stdin can spin "
            "through the prompt loop indefinitely, and the process has to be "
            "killed. A bounded retry count lets a CLI give up predictably and "
            "exit with a real status code."
        ),
        spec=[
            "Add a keyword argument `max_retries` (default `None`) to "
            "`click.prompt` in `src/click/termui.py` only. When `click.prompt` "
            "is called directly (or through any other `click.prompt` wrapper a "
            "library author writes), the new argument controls how many invalid "
            "inputs are tolerated before giving up. This task deliberately does "
            "not change `Parameter` or `Option`; the `@click.option(prompt=True)` "
            "path is out of scope for this task.",
            "`None` means unlimited retries: the current re-prompt-forever "
            "behaviour is preserved exactly, so existing programs are unaffected.",
            "`max_retries=N` tolerates at most `N` invalid inputs. The `N`-th "
            "invalid input is the last one accepted from the stream; the prompt "
            "must not read further input afterwards.",
            "When the budget is exhausted, raise `click.Abort` -- the same "
            "exception click already uses when a user cancels a prompt at the "
            "keyboard, so `standalone_mode` turns it into the standard abort "
            "exit code (1).",
            "Only conversion/validation failures count as retries. An empty "
            "input that falls back to `default` is valid and does not consume "
            "retry budget, and neither does the confirmation re-prompt used by "
            "`confirmation_prompt`.",
            "The error text printed for an invalid input is unchanged, including "
            "the hidden-input variant that prints only `Error: The value you "
            "entered was invalid.`",
            "`max_retries=0` means no invalid input is tolerated: the first "
            "invalid input aborts immediately.",
            "`click.confirm` does not gain this argument; passing it there is "
            "simply ignored by `confirm` (which does not call `prompt`'s retry "
            "logic).",
        ],
        notes=[
            "`prompt` already loops with `while True` and `continue`s after "
            "printing the error; the change is a counter plus a give-up branch "
            "before the `continue`.",
            "`Abort` is imported in `src/click/termui.py` already; no new "
            "imports are needed.",
            "The counter must be reset nowhere -- it counts invalid attempts for "
            "the whole lifetime of one `prompt` call.",
            "Do not echo anything extra when giving up; the caller decides how "
            "to report an abort.",
        ],
        edits=[
            Replace(
                path=_TERMUI,
                start=_SIG_START,
                end=") -> t.Any:",
                new=_SIG_NEW.strip("\n"),
            ),
            InsertAfter(path=_TERMUI, anchor=_DOC_ANCHOR, new=_DOC_NEW.rstrip("\n")),
            Replace(
                path=_TERMUI,
                start=_LOOP_START,
                end="            continue",
                new=_LOOP_NEW.strip("\n"),
            ),
        ],
        new_files=[],
        feature_tests=_FEATURE_TESTS,
        p2p_tests=[
            "tests/test_termui.py",
            "tests/test_prompt.py",
            "tests/test_options.py",
        ],
        difficulty="easy",
        tags=["termui", "prompt", "interactive", "error-handling"],
        expert_time_min=10.0,
        junior_time_min=35.0,
        variation_axis="interactive error-handling policy (bounded retry)",
    )


_FEATURE_TESTS = '''"""Feature tests for the ``max_retries`` argument of ``click.prompt``."""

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

    result = runner.invoke(cmd, input="bad\\nalsobad\\nthird\\n42\\n")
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

    result = runner.invoke(cmd, input="oops\\nnope\\n")
    assert result.exit_code == 1, result.output
    assert "got" not in result.stdout
'''


PROMPT_RETRY_LIMIT = _build()
