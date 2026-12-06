# Let options load a fallback value from an env file

Twelve-factor CLIs read configuration from the environment, but real projects also ship a `.env` file for local development. Today every tool re-implements dotenv loading before it ever reaches click. Adding an `env_file` argument lets an option pick its value up from a file using the same `envvar` name, with predictable precedence.

You are working in a checkout of [pallets/click](https://github.com/pallets/click) at commit
`934813e4d421071a1b3db3973c02fe2721359a6e` (tag `8.1.8`). All python tests for the existing code base pass
at this commit. Your job is to implement the feature described below so that
the hidden acceptance tests for it pass **and** every existing test keeps
passing.

## Requirements

1. Add a new keyword argument `env_file` to `click.Option` (default `None`). Because `@click.option` forwards unknown keyword arguments to the `Option` constructor, `@click.option("--host", envvar="HOST", env_file=".env")` must work without any change to the decorator.
2. When the option gets no value on the command line and no matching environment variable is set, the file named by `env_file` is read and the entry whose key equals the option's `envvar` name becomes the value.
3. Precedence is strictly command line > real environment variable > `env_file` entry > the option's `default`.
4. A value taken from the env file must still be converted by the option's `type`, exactly like an environment-sourced value (including `multiple`/`nargs` splitting).
5. `envvar` may be a list; the first name that is present in the file is used, checked in the given order.
6. The file is parsed as shell-style `KEY=value` lines: blank lines and lines starting with `#` are skipped; an optional leading `export ` prefix is ignored; everything after the first `=` is the value; a surrounding matching pair of single or double quotes is stripped; an unquoted value is whitespace-trimmed; a line with no `=` is ignored.
7. A missing or unreadable `env_file` is not an error: the option behaves as if `env_file` were not passed. A key that maps to an empty string counts as not set.
8. Passing `env_file` without `envvar` raises `TypeError` at construction. Passing `env_file` together with a flag (`is_flag=True`) raises `TypeError`.
9. `click.Argument` must not gain this feature; constructing one with `env_file` raises `TypeError`.

## Hints

- `Option.resolve_envvar_value` is the natural seam -- it already unifies the explicit `envvar` names with the auto-envvar prefix, and `Option.value_from_envvar` (which performs the `multiple` / `nargs` splitting) calls it, so returning the file entry from `resolve_envvar_value` makes splitting work for free.
- Because a non-`None` `value_from_envvar` result is reported as `ParameterSource.ENVIRONMENT`, an env-file value shows up as ENVIRONMENT rather than DEFAULT. That is acceptable; tests assert the resulting value, not the source.
- Standard library only; do not add a dependency.

## Constraints

- Do not modify or delete existing tests. New behaviour is judged by tests
  that are added on top of the repository at the recorded commit.
- Work only with the repository's own language and its existing dependencies;
  do not add new third-party dependencies.
- The feature must be delivered as normal library code in this repository, in
  the same style as the surrounding code (docstrings, typing, error handling).
