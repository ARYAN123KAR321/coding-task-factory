# Support aliases for Choice values

Real CLIs accumulate spellings: users type `py`, `python3` or `python` and mean the same runtime, and `-v` style short forms are common for enum-ish options. `Choice` today rejects anything that is not an exact declared value, so every project repeats the alias in its choices list -- which then leaks `py` into help text and error messages. Aliases let a CLI accept extra spellings while the stored value is always the canonical one.

You are working in a checkout of [pallets/click](https://github.com/pallets/click) at commit
`934813e4d421071a1b3db3973c02fe2721359a6e` (tag `8.1.8`). All python tests for the existing code base pass
at this commit. Your job is to implement the feature described below so that
the hidden acceptance tests for it pass **and** every existing test keeps
passing.

## Requirements

1. Extend `click.Choice` with a third constructor argument `aliases`, a mapping from an accepted alternate spelling to the canonical choice it stands for: `Choice(["python", "pypy"], aliases={"py": "python", "3": ["python", "pypy"]})`. A value may be a single string or a sequence of strings.
2. When a supplied value is not a declared choice, it is compared against the alias keys; on a hit, `convert` returns the canonical choice, never the alias.
3. When an alias maps to a sequence, the first entry that is a declared choice is returned, so `"3"` above yields `"python"`.
4. Alias matching follows the same normalisation as plain choices: `ctx.token_normalize_func` is applied first, and when `case_sensitive=False` the comparison is case-insensitive (so `PY` matches the `py` alias). When `case_sensitive=True` the alias must match exactly.
5. An alias key that maps to a value not present in `choices` raises `ValueError` at construction time.
6. Declaring an alias does not add it to `choices`: help metavars, `get_missing_message`, and the error message for a bad value must still mention only the declared choices.
7. A value that matches neither a choice nor an alias keeps failing with the existing `BadParameter` behaviour.
8. The declared aliases must be readable as the `aliases` attribute, mapping each alias to a tuple of its canonical targets.
9. Tab completion is unchanged: only declared choices are offered.

## Hints

- `Choice.convert` already builds a normalised lookup dict; the alias check belongs after that dict lookup misses, so exact matches stay cheapest and existing behaviour is untouched when `aliases` is not used.
- Keep the canonical-value guarantee absolute: no code path may return an alias string.

## Constraints

- Do not modify or delete existing tests. New behaviour is judged by tests
  that are added on top of the repository at the recorded commit.
- Work only with the repository's own language and its existing dependencies;
  do not add new third-party dependencies.
- The feature must be delivered as normal library code in this repository, in
  the same style as the surrounding code (docstrings, typing, error handling).
