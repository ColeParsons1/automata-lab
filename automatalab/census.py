"""Pattern census: still-life / oscillator / spaceship detection.

Cycle detection works by hashing states.  For a finite :class:`Grid` the
whole buffer is hashed; for an isolated object on the unbounded plane the
pattern is first translated so its bounding box starts at the origin, which
lets the same machinery detect spaceships (a repeat with a non-zero offset).
"""

import random
from collections import Counter
from math import gcd as _gcd

from .engine import Grid, LifeLikeRule
from . import patterns as _patterns

__all__ = [
    "detect_cycle",
    "normalize",
    "canonical",
    "classify",
    "Classification",
    "components",
    "soup_census",
    "known_name",
    "complexity",
    "census_grid",
]


def detect_cycle(grid, rule, max_generations=1000):
    """Run a finite grid until a state repeats.

    Returns ``(first_generation, period)`` where ``first_generation`` is the
    generation at which the cycle is first entered, or ``None`` if no repeat
    was seen within ``max_generations``.
    """
    seen = {grid.key(): 0}
    cur = grid
    for gen in range(1, max_generations + 1):
        cur = rule.step(cur)
        k = cur.key()
        if k in seen:
            return seen[k], gen - seen[k]
        seen[k] = gen
    return None


def normalize(cells):
    """Translate cells so the bounding box starts at (0, 0).

    Returns ``(frozenset_of_cells, (min_x, min_y))``.
    """
    if not cells:
        return frozenset(), (0, 0)
    mx = min(x for x, _ in cells)
    my = min(y for _, y in cells)
    return frozenset((x - mx, y - my) for x, y in cells), (mx, my)


_SYMMETRIES = (
    lambda x, y: (x, y), lambda x, y: (-x, y), lambda x, y: (x, -y), lambda x, y: (-x, -y),
    lambda x, y: (y, x), lambda x, y: (-y, x), lambda x, y: (y, -x), lambda x, y: (-y, -x),
)


def canonical(cells):
    """Orientation-independent key: the smallest sorted tuple over the 8
    rotations/reflections of the normalised pattern."""
    best = None
    for f in _SYMMETRIES:
        norm, _ = normalize([f(x, y) for x, y in cells])
        key = tuple(sorted(norm))
        if best is None or key < best:
            best = key
    return best


class Classification(object):
    """Result of :func:`classify`."""

    __slots__ = ("kind", "period", "displacement", "population", "name", "settle")

    def __init__(self, kind, period=0, displacement=(0, 0), population=0, name=None, settle=0):
        self.kind = kind              # still life | oscillator | spaceship | died | unknown
        self.period = period
        self.displacement = displacement
        self.population = population
        self.name = name
        self.settle = settle          # generations before the cycle was entered

    def label(self):
        if self.name:
            return self.name
        if self.kind == "still life":
            return "still life (%d cells)" % self.population
        if self.kind == "oscillator":
            return "P%d oscillator (%d cells)" % (self.period, self.population)
        if self.kind == "spaceship":
            dx, dy = self.displacement
            return "%s spaceship (%d,%d) (%d cells)" % (self.speed(), dx, dy, self.population)
        return self.kind

    def speed(self):
        """Speed as a reduced fraction of c, e.g. ``c/4`` or ``2c/5``.

        The distance travelled per period is the Chebyshev length of the
        displacement, so an LWSS (2 cells in 4 generations) is ``c/2``.
        """
        dist = max(abs(self.displacement[0]), abs(self.displacement[1]))
        if not dist or not self.period:
            return "0"
        g = _gcd(dist, self.period)
        num, den = dist // g, self.period // g
        if den == 1:
            return "%sc" % ("" if num == 1 else num)
        return "%sc/%d" % ("" if num == 1 else num, den)

    def __repr__(self):
        return "Classification(%r, period=%d, displacement=%r, name=%r)" % (
            self.kind, self.period, self.displacement, self.name)


def classify(cells, rule, max_generations=256, max_population=2000):
    """Classify an isolated pattern on the unbounded plane."""
    if not hasattr(rule, "step_set"):
        raise TypeError("classification needs a two-state life-like rule, not %s"
                        % getattr(rule, "name", rule))
    live = set(cells)
    if not live:
        return Classification("died")
    norm, off = normalize(live)
    seen = {norm: (0, off)}
    cur = live
    for gen in range(1, max_generations + 1):
        cur = rule.step_set(cur)
        if not cur:
            return Classification("died", settle=gen)
        if len(cur) > max_population:
            return Classification("unknown", population=len(cur), settle=gen)
        norm, off = normalize(cur)
        if norm in seen:
            g0, off0 = seen[norm]
            period = gen - g0
            disp = (off[0] - off0[0], off[1] - off0[1])
            if disp != (0, 0):
                kind = "spaceship"
            elif period == 1:
                kind = "still life"
            else:
                kind = "oscillator"
            name = known_name(norm, rule)
            return Classification(kind, period, disp, len(norm), name, settle=g0)
        seen[norm] = (gen, off)
    return Classification("unknown", population=len(cur), settle=max_generations)


_KNOWN = None


def _known_table():
    """Canonical forms of every phase of the library's Life objects."""
    global _KNOWN
    if _KNOWN is None:
        from .rules import LIFE
        table = {}
        for name in ("block", "beehive", "loaf", "boat", "tub", "ship", "pond",
                     "blinker", "toad", "beacon", "pulsar", "pentadecathlon",
                     "glider", "lwss"):
            cur = set(_patterns.get(name))
            for _ in range(16):
                table.setdefault(canonical(cur), name)
                cur = LIFE.step_set(cur)
        _KNOWN = table
    return _KNOWN


def known_name(cells, rule):
    """Name of a well-known Life object, or None (other rules: always None)."""
    from .rules import LIFE
    if rule != LIFE:
        return None
    return _known_table().get(canonical(cells))


def components(cells, gap=2):
    """Group live cells into objects.

    Cells within Chebyshev distance ``gap`` of each other share an object;
    ``gap=2`` keeps cells that influence each other's next generation together.
    """
    remaining = set(cells)
    groups = []
    offsets = [(dx, dy) for dx in range(-gap, gap + 1) for dy in range(-gap, gap + 1)
               if (dx, dy) != (0, 0)]
    while remaining:
        start = remaining.pop()
        group = [start]
        stack = [start]
        while stack:
            x, y = stack.pop()
            for dx, dy in offsets:
                p = (x + dx, y + dy)
                if p in remaining:
                    remaining.remove(p)
                    group.append(p)
                    stack.append(p)
        groups.append(group)
    return groups


def _harvest_escapees(grid, rule, band, record, cache, max_cells=60):
    """Remove spaceships flying out through the dead border and record them.

    Only objects lying wholly in the outer ``band`` cells (and at least two
    cells clear of the band's inner edge, so nothing inside can touch them)
    are considered, and objects over ``max_cells`` are skipped (soup-born
    spaceships are small; big edge blobs are chaos).  An object is harvested when it classifies as a spaceship
    whose displacement points towards the nearest edge.
    """
    w, h = grid.width, grid.height

    def depth(x, y):
        return min(x, y, w - 1 - x, h - 1 - y)

    edge = [(x, y) for (x, y) in grid.live_cells() if depth(x, y) < band]
    for comp in components(edge):
        if len(comp) > max_cells or max(depth(x, y) for x, y in comp) >= band - 2:
            continue
        shape = normalize(comp)[0]
        c = cache.get(shape)
        if c is None:
            c = cache[shape] = classify(comp, rule, max_generations=64,
                                        max_population=4 * max_cells)
        if c.kind != "spaceship":
            continue
        cx = sum(x for x, _ in comp) / float(len(comp))
        cy = sum(y for _, y in comp) / float(len(comp))
        dx, dy = c.displacement
        outward = (dx < 0 and cx < band) or (dx > 0 and cx >= w - band) or \
                  (dy < 0 and cy < band) or (dy > 0 and cy >= h - band)
        if not outward:
            continue
        for x, y in comp:
            grid.cells[y * w + x] = 0
        record(c)


def census_grid(grid, rule, generations, escape=True, band=12, every=16):
    """Run ``grid`` (dead-bordered) and census what is left.

    With ``escape`` on, every ``every`` generations spaceships leaving through
    the border are classified and removed before the wall can wreck them
    (a glider hitting a dead border otherwise turns into a block).
    Returns ``(tally, kinds, periods, escaped, ships, final_live_cells)`` where
    ``ships`` maps each spaceship label seen to ``(period, speed)``.
    """
    tally, kinds, periods = Counter(), Counter(), Counter()
    escaped = [0]
    ships = {}

    def record(c):
        tally[c.label()] += 1
        kinds[c.kind] += 1
        if c.kind in ("oscillator", "spaceship"):
            periods[c.period] += 1
        if c.kind == "spaceship":
            ships[c.label()] = (c.period, c.speed())

    def record_escape(c):
        escaped[0] += 1
        record(c)

    cache = {}     # classification is translation invariant, so memoise by shape
    use_escape = escape and not grid.wrap and min(grid.width, grid.height) > 2 * band
    for gen in range(1, generations + 1):
        grid = rule.step(grid)
        if use_escape and gen % every == 0:
            _harvest_escapees(grid, rule, band, record_escape, cache)
    live = grid.live_cells()
    for comp in components(live):
        record(classify(comp, rule))
    return tally, kinds, periods, escaped[0], ships, live


def soup_census(rule, width=64, height=64, density=0.35, seed=1, generations=600,
                soups=1, escape=True):
    """Run random soups on a dead-bordered grid and census the debris.

    Returns ``(Counter(label -> count), stats)`` where ``stats`` holds totals
    by kind, oscillator/spaceship periods, the number of spaceships caught
    escaping through the border, and the final generation's population.
    """
    if not isinstance(rule, LifeLikeRule):
        raise TypeError("soup census needs a two-state life-like rule")
    rng = random.Random(seed)
    tally = Counter()
    kinds = Counter()
    periods = Counter()
    final_pop = 0
    escaped = 0
    ships = {}
    for _ in range(soups):
        s = rng.randrange(1 << 30)
        mx, my = width // 4, height // 4
        grid = Grid.random(width, height, density, seed=s, wrap=False,
                           region=(mx, my, width - 2 * mx, height - 2 * my))
        t, k, p, e, sh, live = census_grid(grid, rule, generations, escape=escape)
        ships.update(sh)
        tally.update(t)
        kinds.update(k)
        periods.update(p)
        escaped += e
        final_pop += len(live)
    stats = {"kinds": dict(kinds), "final_population": final_pop, "soups": soups,
             "periods": dict(periods), "escaped": escaped, "ships": ships}
    return tally, stats


def complexity(tally, stats):
    """Summary statistics of a soup census, used to compare rules.

    ``objects`` counts every classified debris object; ``diversity`` is the
    number of distinct labels; ``entropy`` is the Shannon entropy (bits) of
    the label distribution; ``classified`` is the share of objects that
    reached a still life, oscillator or spaceship (not died / unknown);
    ``max_period`` is the longest oscillator or spaceship period seen.
    """
    from math import log
    labels = dict((k, v) for k, v in tally.items() if k not in ("died", "unknown"))
    total = sum(tally.values())
    alive = sum(labels.values())
    entropy = 0.0
    for v in labels.values():
        p = v / float(alive)
        entropy -= p * log(p, 2)
    periods = stats.get("periods", {})
    return {
        "objects": alive,
        "diversity": len(labels),
        "entropy": round(entropy + 0.0, 4),
        "classified": round(alive / float(total), 4) if total else 0.0,
        "max_period": max(periods) if periods else 0,
    }
