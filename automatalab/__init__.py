"""automata-lab: a small cellular-automata laboratory (stdlib only)."""

from .engine import Grid, LifeLikeRule, parse_rule, run, step, step_set
from .rules import (LIFE, HIGHLIFE, SEEDS, DAY_AND_NIGHT, WIREWORLD, BRIANS_BRAIN,
                    STAR_WARS, WireworldRule, GenerationsRule)

__version__ = "0.1.0"

__all__ = ["Grid", "LifeLikeRule", "parse_rule", "run", "step", "step_set",
           "LIFE", "HIGHLIFE", "SEEDS", "DAY_AND_NIGHT", "WIREWORLD", "WireworldRule",
           "BRIANS_BRAIN", "STAR_WARS", "GenerationsRule"]
