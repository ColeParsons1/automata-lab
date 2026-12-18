"""Core cellular-automaton engine.

Two representations are supported:

* :class:`Grid` -- a finite rectangular grid of integer cell states stored in a
  ``bytearray``.  Edges either wrap (torus) or are permanently dead.
* plain ``set`` objects of ``(x, y)`` tuples -- an unbounded plane used by the
  pattern census for classifying isolated objects (see :func:`step_set`).

Rules are objects exposing ``step(grid) -> Grid``.  Life-like rules are written
in B/S notation (``B3/S23``) and parsed by :func:`parse_rule`.
"""

import random
import re

__all__ = [
    "Grid",
    "LifeLikeRule",
    "parse_rule",
    "step",
    "run",
    "step_set",
    "NEIGHBOR_OFFSETS",
]

NEIGHBOR_OFFSETS = (
    (-1, -1), (0, -1), (1, -1),
    (-1, 0), (1, 0),
    (-1, 1), (0, 1), (1, 1),
)

_NEIGHBOR_CACHE = {}


def _neighbor_table(width, height, wrap):
    """Return a cached list of neighbour-index tuples for every cell."""
    key = (width, height, wrap)
    table = _NEIGHBOR_CACHE.get(key)
    if table is not None:
        return table
    table = []
    for y in range(height):
        for x in range(width):
            nbrs = []
            for dx, dy in NEIGHBOR_OFFSETS:
                nx, ny = x + dx, y + dy
                if wrap:
                    nx %= width
                    ny %= height
                elif not (0 <= nx < width and 0 <= ny < height):
                    continue
                nbrs.append(ny * width + nx)
            table.append(tuple(nbrs))
    _NEIGHBOR_CACHE[key] = table
    return table


class Grid(object):
    """A finite grid of small integer states (0 = dead / empty)."""

    __slots__ = ("width", "height", "wrap", "cells")

    def __init__(self, width, height, wrap=True, cells=None):
        if width <= 0 or height <= 0:
            raise ValueError("grid dimensions must be positive")
        self.width = int(width)
        self.height = int(height)
        self.wrap = bool(wrap)
        if cells is None:
            self.cells = bytearray(self.width * self.height)
        else:
            if len(cells) != self.width * self.height:
                raise ValueError("cell buffer has wrong length")
            self.cells = bytearray(cells)

    # -- construction -----------------------------------------------------
    @classmethod
    def from_cells(cls, width, height, coords, wrap=True, state=1, offset=(0, 0)):
        grid = cls(width, height, wrap)
        ox, oy = offset
        for x, y in coords:
            grid.set(x + ox, y + oy, state)
        return grid

    @classmethod
    def random(cls, width, height, density=0.3, seed=None, wrap=True, region=None):
        """Random soup.  ``region`` = (x0, y0, w, h) limits where cells appear."""
        rng = random.Random(seed)
        grid = cls(width, height, wrap)
        x0, y0, w, h = region if region else (0, 0, width, height)
        for y in range(y0, y0 + h):
            for x in range(x0, x0 + w):
                if rng.random() < density:
                    grid.set(x, y, 1)
        return grid

    def copy(self):
        return Grid(self.width, self.height, self.wrap, self.cells)

    # -- access -----------------------------------------------------------
    def index(self, x, y):
        if self.wrap:
            x %= self.width
            y %= self.height
        elif not (0 <= x < self.width and 0 <= y < self.height):
            raise IndexError("cell (%d, %d) outside grid" % (x, y))
        return y * self.width + x

    def get(self, x, y):
        if not self.wrap and not (0 <= x < self.width and 0 <= y < self.height):
            return 0
        return self.cells[self.index(x, y)]

    def set(self, x, y, state=1):
        if not self.wrap and not (0 <= x < self.width and 0 <= y < self.height):
            return
        self.cells[self.index(x, y)] = state

    def live_cells(self, state=None):
        """Coordinates of non-zero cells (or cells equal to ``state``)."""
        w = self.width
        if state is None:
            return [(i % w, i // w) for i, v in enumerate(self.cells) if v]
        return [(i % w, i // w) for i, v in enumerate(self.cells) if v == state]

    def population(self, state=None):
        if state is None:
            return self.width * self.height - self.cells.count(0)
        return self.cells.count(state)

    def key(self):
        """Hashable snapshot of the full state (used for cycle detection)."""
        return bytes(self.cells)

    def neighbors(self):
        return _neighbor_table(self.width, self.height, self.wrap)

    def __eq__(self, other):
        return (isinstance(other, Grid) and self.width == other.width
                and self.height == other.height and self.cells == other.cells)

    def __ne__(self, other):
        return not self.__eq__(other)

    def __repr__(self):
        return "Grid(%dx%d, pop=%d)" % (self.width, self.height, self.population())

    def to_text(self, chars=".O23"):
        rows = []
        for y in range(self.height):
            row = self.cells[y * self.width:(y + 1) * self.width]
            rows.append("".join(chars[v] for v in row))
        return "\n".join(rows)


class LifeLikeRule(object):
    """Outer-totalistic two-state rule written as B<digits>/S<digits>."""

    states = 2
    palette = ("#0b0f17", "#7ee787")
    state_names = ("dead", "alive")

    def __init__(self, birth, survive, name=None):
        birth = frozenset(int(b) for b in birth)
        survive = frozenset(int(s) for s in survive)
        for n in birth | survive:
            if not 0 <= n <= 8:
                raise ValueError("neighbour counts must be 0..8, got %d" % n)
        if 0 in birth:
            # B0 rules need strobing to work on a finite dead background.
            raise ValueError("B0 rules are not supported")
        self.birth = birth
        self.survive = survive
        self.name = name or self.notation

    @property
    def notation(self):
        return "B%s/S%s" % ("".join(str(n) for n in sorted(self.birth)),
                            "".join(str(n) for n in sorted(self.survive)))

    def __eq__(self, other):
        return (isinstance(other, LifeLikeRule) and self.birth == other.birth
                and self.survive == other.survive)

    def __ne__(self, other):
        return not self.__eq__(other)

    def __hash__(self):
        return hash((self.birth, self.survive))

    def __repr__(self):
        return "LifeLikeRule(%s)" % self.notation

    def step(self, grid):
        cells = grid.cells
        nbr = grid.neighbors()
        counts = {}
        get = counts.get
        live = [i for i, v in enumerate(cells) if v]
        for i in live:
            for j in nbr[i]:
                counts[j] = get(j, 0) + 1
        out = bytearray(len(cells))
        birth, survive = self.birth, self.survive
        for j, c in counts.items():
            if cells[j]:
                if c in survive:
                    out[j] = 1
            elif c in birth:
                out[j] = 1
        if 0 in survive:
            for i in live:
                if i not in counts:
                    out[i] = 1
        return Grid(grid.width, grid.height, grid.wrap, out)

    def step_set(self, live):
        counts = {}
        get = counts.get
        for (x, y) in live:
            for dx, dy in NEIGHBOR_OFFSETS:
                p = (x + dx, y + dy)
                counts[p] = get(p, 0) + 1
        birth, survive = self.birth, self.survive
        nxt = set()
        for p, c in counts.items():
            if p in live:
                if c in survive:
                    nxt.add(p)
            elif c in birth:
                nxt.add(p)
        if 0 in survive:
            for p in live:
                if p not in counts:
                    nxt.add(p)
        return nxt


_BS_RE = re.compile(r"^\s*B([0-8]*)\s*/?\s*S([0-8]*)\s*$", re.I)
_SB_RE = re.compile(r"^\s*S?([0-8]*)\s*/\s*B?([0-8]*)\s*$", re.I)
_SB_SPLIT_RE = re.compile(r"^\s*S([0-8]*)\s*/?\s*B([0-8]*)\s*$", re.I)


def parse_rule(text):
    """Parse a rule string.

    Accepted forms (case-insensitive):

    * ``B3/S23`` or ``b3s23`` (birth/survival)
    * ``S23/B3`` (survival first, explicit letters)
    * ``23/3`` (classic MCell/Golly survival/birth order)
    * a registered rule name such as ``life``, ``highlife`` or ``wireworld``
    """
    if not isinstance(text, str) or not text.strip():
        raise ValueError("empty rule string")
    from . import rules as _rules  # local import avoids a cycle
    named = _rules.lookup(text)
    if named is not None:
        return named
    m = _BS_RE.match(text)
    if m:
        return LifeLikeRule(m.group(1), m.group(2))
    m = _SB_SPLIT_RE.match(text)
    if m:
        return LifeLikeRule(m.group(2), m.group(1))
    if "/" in text and not re.search(r"[A-Za-z]", text):
        m = _SB_RE.match(text)
        if m:
            return LifeLikeRule(m.group(2), m.group(1))
    raise ValueError("cannot parse rule %r (expected e.g. B3/S23)" % text)


def step(grid, rule):
    """Advance ``grid`` one generation under ``rule``."""
    return rule.step(grid)


def run(grid, rule, generations):
    """Return the list ``[g0, g1, ..., gN]`` of successive generations."""
    frames = [grid]
    cur = grid
    for _ in range(generations):
        cur = rule.step(cur)
        frames.append(cur)
    return frames


def step_set(live, rule):
    """Advance an unbounded set of live ``(x, y)`` cells one generation."""
    if not hasattr(rule, "step_set"):
        raise TypeError("rule %r has no unbounded-plane implementation" % rule)
    return rule.step_set(live)
