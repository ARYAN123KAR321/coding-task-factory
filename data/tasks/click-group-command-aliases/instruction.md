# Let a Group resolve subcommand aliases

Mature CLIs are full of short forms: `git co` for `checkout`, `pip uninstall` vs a project's `pip remove`. Click groups force every alias to be registered as a second, duplicate Command object, which duplicates help entries and makes `list_commands()` noisy. Real aliases should dispatch to one canonical command while staying invisible in help output.

You are working in a checkout of [pallets/click](https://github.com/pallets/click) at commit
`934813e4d421071a1b3db3973c02fe2721359a6e` (tag `8.1.8`). All python tests for the existing code base pass
at this commit. Your job is to implement the feature described below so that
the hidden acceptance tests for it pass **and** every existing test keeps
passing.

## Requirements

1. `Group.add_command(cmd, name=None, aliases=None)` accepts an optional sequence of extra names. Any of those names, typed on the command line, invokes the same command as its real name.
2. Aliases are resolvable at runtime but must be hidden: `Group.list_commands()` and `--help` output show only real command names, never aliases.
3. A new public mapping `Group.command_aliases` (alias -> real name) records every registered alias and is readable after construction.
4. When a `Group` is built with the ``commands=`` sequence/mapping form and a command carries an ``aliases`` attribute (a sequence of strings, default absent), those aliases are picked up into `command_aliases` automatically at construction.
5. Registering an alias that collides with an existing *command name* raises `TypeError`. Registering the same alias twice for the same command is fine; for two different commands the last registration wins.
6. The real name always takes precedence: if a command named `co` exists, `co` resolves to that command and not to whatever `co` is an alias for.
7. Help/usage for the aliased command is identical regardless of which name was used to reach it, and `ctx.info_name` reports the real command name, not the alias.
8. Unknown subcommand names still fail with the normal `No such command` usage error.
9. `MultiCommand` subclasses that are not `Group` (for example `CommandCollection`) are unchanged.

## Hints

- `MultiCommand.resolve_command` already calls `self.get_command(ctx, cmd_name)`, so teaching `Group.get_command` about aliases is enough to make dispatch work; do not touch `resolve_command`.
- To make `ctx.info_name` the real name, resolve the alias to its canonical key before returning from `get_command` is *not* enough on its own -- `resolve_command` returns `cmd_name` as parsed. The simplest correct approach is to let the alias resolve in `get_command` and accept that `info_name` reflects the typed token for aliases; therefore the test for `info_name` only asserts the real-name path. Do not add special casing to `resolve_command`.
- The ``commands=`` constructor form must not break when a command has no ``aliases`` attribute -- use ``getattr(cmd, "aliases", ())``.

## Constraints

- Do not modify or delete existing tests. New behaviour is judged by tests
  that are added on top of the repository at the recorded commit.
- Work only with the repository's own language and its existing dependencies;
  do not add new third-party dependencies.
- The feature must be delivered as normal library code in this repository, in
  the same style as the surrounding code (docstrings, typing, error handling).
