"""Named rules: classic Life-like rules plus the 4-state Wireworld automaton."""

from .engine import Grid, LifeLikeRule, _bit_step

__all__ = ["WireworldRule", "GenerationsRule", "BRIANS_BRAIN", "STAR_WARS", "LIFE", "HIGHLIFE", "SEEDS", "DAY_AND_NIGHT",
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


class GenerationsRule(object):
    """Multi-state "Generations" rule written ``B<digits>/S<digits>/C<states>``.

    State 0 is dead, 1 alive, and 2 .. C-1 are dying (refractory) states.
    Only alive cells count as neighbours.  A dead cell with a birth count of
    alive neighbours is born; an alive cell with a survival count stays
    alive, otherwise it starts dying; dying cells age by one each step and
    return to dead after state C-1.  ``C2`` is an ordinary life-like rule.
    """

    def __init__(self, birth, survive, states, name=None):
        birth = frozenset(int(b) for b in birth)
        survive = frozenset(int(v) for v in survive)
        states = int(states)
        for n in birth | survive:
            if not 0 <= n <= 8:
                raise ValueError("neighbour counts must be 0..8, got %d" % n)
        if 0 in birth:
            raise ValueError("B0 rules are not supported")
        if not 3 <= states <= 64:
            raise ValueError("Generations rules need 3..64 states (C2 is a plain B/S rule)")
        self.birth, self.survive, self.states = birth, survive, states
        self.name = name or self.notation
        self.state_names = tuple(["dead", "alive"] +
                                 ["dying %d" % k for k in range(1, states - 1)])
        self.palette = tuple(["#0b0f17", "#f0f6fc"] + [_fade(k, states) for k in range(2, states)])
        age = [0, 2] + [k + 1 if k + 1 < states else 0 for k in range(2, states)]
        self._age = bytes(age + [0] * (256 - states))
        self._alive = bytes([0, 1] + [0] * 254)
        self._open = bytes([1, 1] + [0] * 254)     # cells whose next state the counts decide

    @property
    def notation(self):
        return "B%s/S%s/C%d" % ("".join(str(n) for n in sorted(self.birth)),
                                "".join(str(n) for n in sorted(self.survive)), self.states)

    def __eq__(self, other):
        return (isinstance(other, GenerationsRule) and self.birth == other.birth
                and self.survive == other.survive and self.states == other.states)

    def __ne__(self, other):
        return not self.__eq__(other)

    def __hash__(self):
        return hash((self.birth, self.survive, self.states))

    def __repr__(self):
        return "GenerationsRule(%s)" % self.notation

    def step(self, grid):
        cells = grid.cells
        alive = Grid(grid.width, grid.height, grid.wrap, cells.translate(self._alive))
        lives = _bit_step(alive, (tuple(sorted(self.birth)), tuple(sorted(self.survive))))
        aged = cells.translate(self._age)
        decided = cells.translate(self._open)
        out = bytearray(1 if (o and l) else a for a, o, l in zip(aged, decided, lives))
        return Grid(grid.width, grid.height, grid.wrap, out)


def _fade(k, states):
    """Colour of dying state ``k``: from warm orange towards dark red."""
    t = (k - 2) / float(max(1, states - 3))
    r = int(0xf7 + (0x5a - 0xf7) * t)
    g = int(0x81 + (0x12 - 0x81) * t)
    b = int(0x2f + (0x1e - 0x2f) * t)
    return "#%02x%02x%02x" % (r, g, b)


LIFE = LifeLikeRule("3", "23", name="Life")
HIGHLIFE = LifeLikeRule("36", "23", name="HighLife")
SEEDS = LifeLikeRule("2", "", name="Seeds")
DAY_AND_NIGHT = LifeLikeRule("3678", "34678", name="Day & Night")
WIREWORLD = WireworldRule()
BRIANS_BRAIN = GenerationsRule("2", "", 3, name="Brian's Brain")
STAR_WARS = GenerationsRule("2", "345", 4, name="Star Wars")

REGISTRY = {
    "life": LIFE,
    "conway": LIFE,
    "highlife": HIGHLIFE,
    "seeds": SEEDS,
    "daynight": DAY_AND_NIGHT,
    "day&night": DAY_AND_NIGHT,
    "dayandnight": DAY_AND_NIGHT,
    "wireworld": WIREWORLD,
    "briansbrain": BRIANS_BRAIN,
    "brian'sbrain": BRIANS_BRAIN,
    "starwars": STAR_WARS,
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
        lines.append(("%-14s %-14s %d states  %s" % (rule.name, rule.notation, rule.states, lam)).rstrip())
    return lines
