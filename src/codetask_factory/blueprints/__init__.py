"""Feature blueprints for the configured starting repository.

Each blueprint is an independent, substantively different feature-development
task. They vary along different behavioural axes (new type conversion, new
value-source precedence, new matching semantics for an existing type, new
command dispatch rule, new interactive error-handling policy) rather than along
wording, so they satisfy the "5 substantively different tasks" Track 1 rule.
"""

from __future__ import annotations

from .choice_aliases import CHOICE_ALIASES
from .duration_type import DURATION_PARAM_TYPE
from .env_file_option import ENV_FILE_OPTION
from .group_aliases import GROUP_COMMAND_ALIASES
from .prompt_retries import PROMPT_RETRY_LIMIT

# Order is the emission order; the variation axes are recorded per blueprint.
BLUEPRINTS = [
    DURATION_PARAM_TYPE,
    ENV_FILE_OPTION,
    CHOICE_ALIASES,
    GROUP_COMMAND_ALIASES,
    PROMPT_RETRY_LIMIT,
]

__all__ = [
    "BLUEPRINTS",
    "DURATION_PARAM_TYPE",
    "ENV_FILE_OPTION",
    "CHOICE_ALIASES",
    "GROUP_COMMAND_ALIASES",
    "PROMPT_RETRY_LIMIT",
]
