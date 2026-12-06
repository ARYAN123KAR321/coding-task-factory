# Add a Duration parameter type to click.types

Command line tools constantly take time spans -- timeouts, retry delays, cache TTLs -- but click has no built-in way to accept a value like `1h30m`. Today every project hand-rolls the same regex in a callback. A first-class `Duration` type removes that boilerplate and gives consistent error messages.

You are working in a checkout of [pallets/click](https://github.com/pallets/click) at commit
`934813e4d421071a1b3db3973c02fe2721359a6e` (tag `8.1.8`). All python tests for the existing code base pass
at this commit. Your job is to implement the feature described below so that
the hidden acceptance tests for it pass **and** every existing test keeps
passing.

## Requirements

1. Add a public `Duration` class to `click.types` that subclasses `ParamType`. It converts a time span into a number of seconds.
2. A string value is a sequence of `<quantity><unit>` pairs separated by whitespace, e.g. `1h30m`, `3d`, `500ms`. Units are `ns`, `us`, `ms`, `s`, `m`, `h`, `d`, `w` (case-insensitive). Units may be written with or without a separating space, so both `1h30m` and `1h 30m` are accepted.
3. Quantities may be integers or decimals and may be signed, e.g. `-1.5h`. Each unit scales its quantity: `ns`=1e-9, `us`=1e-6, `ms`=1e-3, `s`=1, `m`=60, `h`=3600, `d`=86400, `w`=604800.
4. `Duration(default_unit="s", allow_negative=True)` is the signature. `default_unit` is the unit applied to a quantity that has no unit suffix, so with the default a bare `90` converts to `90`. Constructing with an unknown `default_unit` raises `ValueError`.
5. With `allow_negative=False`, a value whose total is negative fails validation with `BadParameter`; with `True` (the default) it is accepted and the result is negative.
6. When the converted total is a whole number, return an `int`; otherwise return a `float`. So `1h30m` yields `5400` (int) while `1500ms` yields `1.5` (float).
7. An empty or whitespace-only string fails validation with a `BadParameter`. An unknown unit suffix (for example `5x`) fails with a `BadParameter` that names the offending unit.
8. Passing an actual number (int or float) is also accepted and is interpreted in `default_unit`; a boolean is not treated as a number.
9. Expose the type at package level as `click.Duration` (the class).

## Hints

- `ParamType.__call__` already routes through `convert`, so a correctly written `convert` makes `@click.option(..., type=Duration())` work without touching the parser.
- Keep the implementation dependency-free: the standard library and modules already imported by `src/click/types.py` are sufficient.
- Use `self.fail(...)` for invalid input rather than raising `BadParameter` directly, so click attaches the parameter and usage context the way its other types do.

## Constraints

- Do not modify or delete existing tests. New behaviour is judged by tests
  that are added on top of the repository at the recorded commit.
- Work only with the repository's own language and its existing dependencies;
  do not add new third-party dependencies.
- The feature must be delivered as normal library code in this repository, in
  the same style as the surrounding code (docstrings, typing, error handling).
