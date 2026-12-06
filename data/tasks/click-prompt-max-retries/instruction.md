# Add a retry limit to click.prompt

`click.prompt` re-asks forever when the input never converts. That is fine interactively, but it hangs unattended runs: a CI job, a `curl | sh` installer, or a pipeline with a closed stdin can spin through the prompt loop indefinitely, and the process has to be killed. A bounded retry count lets a CLI give up predictably and exit with a real status code.

You are working in a checkout of [pallets/click](https://github.com/pallets/click) at commit
`934813e4d421071a1b3db3973c02fe2721359a6e` (tag `8.1.8`). All python tests for the existing code base pass
at this commit. Your job is to implement the feature described below so that
the hidden acceptance tests for it pass **and** every existing test keeps
passing.

## Requirements

1. Add a keyword argument `max_retries` (default `None`) to `click.prompt` in `src/click/termui.py` only. When `click.prompt` is called directly (or through any other `click.prompt` wrapper a library author writes), the new argument controls how many invalid inputs are tolerated before giving up. This task deliberately does not change `Parameter` or `Option`; the `@click.option(prompt=True)` path is out of scope for this task.
2. `None` means unlimited retries: the current re-prompt-forever behaviour is preserved exactly, so existing programs are unaffected.
3. `max_retries=N` tolerates at most `N` invalid inputs. The `N`-th invalid input is the last one accepted from the stream; the prompt must not read further input afterwards.
4. When the budget is exhausted, raise `click.Abort` -- the same exception click already uses when a user cancels a prompt at the keyboard, so `standalone_mode` turns it into the standard abort exit code (1).
5. Only conversion/validation failures count as retries. An empty input that falls back to `default` is valid and does not consume retry budget, and neither does the confirmation re-prompt used by `confirmation_prompt`.
6. The error text printed for an invalid input is unchanged, including the hidden-input variant that prints only `Error: The value you entered was invalid.`
7. `max_retries=0` means no invalid input is tolerated: the first invalid input aborts immediately.
8. `click.confirm` does not gain this argument; passing it there is simply ignored by `confirm` (which does not call `prompt`'s retry logic).

## Hints

- `prompt` already loops with `while True` and `continue`s after printing the error; the change is a counter plus a give-up branch before the `continue`.
- `Abort` is imported in `src/click/termui.py` already; no new imports are needed.
- The counter must be reset nowhere -- it counts invalid attempts for the whole lifetime of one `prompt` call.
- Do not echo anything extra when giving up; the caller decides how to report an abort.

## Constraints

- Do not modify or delete existing tests. New behaviour is judged by tests
  that are added on top of the repository at the recorded commit.
- Work only with the repository's own language and its existing dependencies;
  do not add new third-party dependencies.
- The feature must be delivered as normal library code in this repository, in
  the same style as the surrounding code (docstrings, typing, error handling).
