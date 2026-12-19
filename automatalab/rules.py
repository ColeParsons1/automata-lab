"""Named rules: classic Life-like rules plus the 4-state Wireworld automaton."""

from .engine import Grid, LifeLikeRule

__all__ = ["WireworldRule", "LIFE", "HIGHLIFE", "SEEDS", "DAY_AND_NIGHT",
           "WIREWORLD", "REGISTRY", "lookup", "describe"]


class WireworldRule(object):
    """Brian Silverman's Wireworld.

    States: 0 empty, 1 electron head, 2 electron tail, 3 conductor.

    * head      -> tail
    * tail      -> conductor
    * conductor -> head if exactly 1 or 2 neighbouring cells are heads
    """

    EMPTY, HEAD, TAIL, WIRE = 0, 1, 2, 3
    states = 4
    name = "Wireworld"
    notation = "Wireworld"
    palette = ("#0b0f17", "#58a6ff", "#f85149", "#d29922")
    state_names = ("empty", "electron head", "electron tail", "conductor")

    def __eq__(self, other):
        return isinstance(other, WireworldRule)

    def __ne__(self, other):
        return not self.__eq__(other)

    def __hash__(self):
        return hash("wireworld")

    def __repr__(self):
        return "WireworldRule()"

    def step(self, grid):
        cells = grid.cells
        nbr = grid.neighbors()
        out = bytearray(len(cells))
        head_counts = {}
        get = head_counts.get
        for i, v in enumerate(cells):
            if v == 1:
                out[i] = 2
                for j in nbr[i]:
                    head_counts[j] = get(j, 0) + 1
            elif v == 2:
                out[i] = 3
            elif v == 3:
                out[i] = 3
        for j, c in head_counts.items():
            if cells[j] == 3 and (c == 1 or c == 2):
                out[j] = 1
        return Grid(grid.width, grid.height, grid.wrap, out)


LIFE = LifeLikeRule("3", "23", name="Life")
HIGHLIFE = LifeLikeRule("36", "23", name="HighLife")
SEEDS = LifeLikeRule("2", "", name="Seeds")
DAY_AND_NIGHT = LifeLikeRule("3678", "34678", name="Day & Night")
WIREWORLD = WireworldRule()

REGISTRY = {
    "life": LIFE,
    "conway": LIFE,
    "highlife": HIGHLIFE,
    "seeds": SEEDS,
    "daynight": DAY_AND_NIGHT,
    "day&night": DAY_AND_NIGHT,
    "dayandnight": DAY_AND_NIGHT,
    "wireworld": WIREWORLD,
}


def lookup(name):
    """Return a registered rule for ``name`` (case/space-insensitive) or None."""
    key = "".join(name.lower().split()).replace("-", "").replace("_", "")
    return REGISTRY.get(key)


def describe():
    """Lines describing every distinct registered rule."""
    seen = []
    for rule in REGISTRY.values():
        if rule not in seen:
            seen.append(rule)
    from .sweep import langton_lambda
    lines = []
    for rule in seen:
        lam = ("lambda %.3f" % langton_lambda(rule)) if isinstance(rule, LifeLikeRule) else ""
        lines.append(("%-12s %-14s %d states  %s" % (rule.name, rule.notation, rule.states, lam)).rstrip())
    return lines
