"""Pattern library and parsers (ASCII art and standard Life RLE)."""

import re

__all__ = ["parse_ascii", "parse_rle", "to_rle", "PATTERNS", "get", "wireworld_clocks"]


def parse_ascii(text, alive="O*#X"):
    """Parse ASCII art into a list of live ``(x, y)`` cells."""
    cells = []
    lines = [ln for ln in text.strip("\n").splitlines()]
    for y, line in enumerate(lines):
        for x, ch in enumerate(line):
            if ch in alive:
                cells.append((x, y))
    return cells


def parse_rle(text):
    """Parse the common ``x = .., y = .., rule = ..`` RLE format.

    Returns ``(cells, rule_string_or_None)``.  Multi-state letters other than
    ``b``/``.`` count as alive.  Whitespace between tags is ignored, and a
    Golly bounded-grid suffix on the rule (``B3/S23:T40,30``) is dropped.
    """
    rule = None
    body = []
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("x") and "=" in s:
            m = re.search(r"rule\s*=\s*([^,\s]+)", s)
            if m:
                rule = m.group(1).split(":")[0]
            continue
        body.append(s)
    data = "".join(body)
    cells = []
    x = y = 0
    count = ""
    for ch in data:
        if ch.isspace():
            continue
        if ch.isdigit():
            count += ch
            continue
        n = int(count) if count else 1
        count = ""
        if ch == "!":
            break
        if ch == "$":
            y += n
            x = 0
        elif ch in "b.":
            x += n
        else:
            for _ in range(n):
                cells.append((x, y))
                x += 1
    return cells, rule


def to_rle(cells, rule=None, comment=None, width=70):
    """Encode live ``(x, y)`` cells as standard RLE (inverse of :func:`parse_rle`).

    The pattern is translated so its bounding box starts at the origin; runs
    are ``b`` (dead), ``o`` (alive) and ``$`` (end of row), trailing dead cells
    are omitted and lines are wrapped at ``width`` characters.
    """
    cells = set(cells)
    lines = []
    if comment:
        lines.append("#C " + comment)
    if not cells:
        lines.append("x = 0, y = 0" + (", rule = %s" % rule if rule else ""))
        lines.append("!")
        return "\n".join(lines) + "\n"
    x0 = min(x for x, _ in cells)
    y0 = min(y for _, y in cells)
    w = max(x for x, _ in cells) - x0 + 1
    h = max(y for _, y in cells) - y0 + 1
    lines.append("x = %d, y = %d%s" % (w, h, (", rule = %s" % rule) if rule else ""))
    tokens = []

    def emit(n, ch):
        tokens.append(("%d%s" % (n, ch)) if n > 1 else ch)

    pending_rows = 0
    for y in range(h):
        row = [(x + x0, y + y0) in cells for x in range(w)]
        if not any(row):
            pending_rows += 1
            continue
        if tokens or pending_rows:
            emit(pending_rows + (1 if tokens else 0), "$")
        pending_rows = 0
        x = 0
        last = max(i for i, v in enumerate(row) if v)
        while x <= last:
            v = row[x]
            n = 1
            while x + n <= last and row[x + n] == v:
                n += 1
            emit(n, "o" if v else "b")
            x += n
    tokens.append("!")
    line = ""
    for t in tokens:
        if len(line) + len(t) > width:
            lines.append(line)
            line = ""
        line += t
    lines.append(line)
    return "\n".join(lines) + "\n"


_ASCII = {
    # still lifes
    "block": "OO\nOO",
    "beehive": ".OO.\nO..O\n.OO.",
    "loaf": ".OO.\nO..O\n.O.O\n..O.",
    "boat": "OO.\nO.O\n.O.",
    "tub": ".O.\nO.O\n.O.",
    "ship": "OO.\nO.O\n.OO",
    "pond": ".OO.\nO..O\nO..O\n.OO.",
    # oscillators
    "blinker": "OOO",
    "toad": ".OOO\nOOO.",
    "beacon": "OO..\nOO..\n..OO\n..OO",
    "pulsar": "\n".join([
        "..OOO...OOO..",
        ".............",
        "O....O.O....O",
        "O....O.O....O",
        "O....O.O....O",
        "..OOO...OOO..",
        ".............",
        "..OOO...OOO..",
        "O....O.O....O",
        "O....O.O....O",
        "O....O.O....O",
        ".............",
        "..OOO...OOO..",
    ]),
    "pentadecathlon": "..O....O..\nOO.OOOO.OO\n..O....O..",
    # spaceships
    "glider": ".O.\n..O\nOOO",
    "lwss": ".O..O\nO....\nO...O\nOOOO.",
    # methuselahs / guns
    "r-pentomino": ".OO\nOO.\n.O.",
    "acorn": ".O.....\n...O...\nOO..OOO",
    "gosper-gun": "\n".join([
        "........................O...........",
        "......................O.O...........",
        "............OO......OO............OO",
        "...........O...O....OO............OO",
        "OO........O.....O...OO..............",
        "OO........O...O.OO....O.O...........",
        "..........O.....O.......O...........",
        "...........O...O....................",
        "............OO......................",
    ]),
    # HighLife replicator
    "replicator": "..OOO\n.O..O\nO...O\nO..O.\nOOO..",
}

PATTERNS = dict((name, parse_ascii(art)) for name, art in _ASCII.items())


def get(name):
    """Return the live cells of a named pattern (KeyError if unknown)."""
    key = name.lower()
    if key not in PATTERNS:
        raise KeyError("unknown pattern %r; known: %s" % (name, ", ".join(sorted(PATTERNS))))
    return list(PATTERNS[key])


def _loop(x0, y0, w, h):
    """Perimeter cells of a w x h rectangle, clockwise from the top-left."""
    pts = []
    for x in range(x0, x0 + w):
        pts.append((x, y0))
    for y in range(y0 + 1, y0 + h):
        pts.append((x0 + w - 1, y))
    for x in range(x0 + w - 2, x0 - 1, -1):
        pts.append((x, y0 + h - 1))
    for y in range(y0 + h - 2, y0, -1):
        pts.append((x0, y))
    return pts


def wireworld_clocks(width=96, height=64):
    """A Wireworld circuit: three clock loops of different periods driving
    long wires that branch and merge.  Returns ``{(x, y): state}``."""
    cells = {}

    def wire(points):
        for p in points:
            cells.setdefault(p, 3)

    specs = [(4, 6, 8, 5), (4, 26, 12, 6), (4, 46, 6, 4)]
    for (x0, y0, w, h) in specs:
        loop = _loop(x0, y0, w, h)
        wire(loop)
        # one electron travelling clockwise: head ahead of tail
        cells[loop[2]] = 1
        cells[loop[1]] = 2
        # output wire leaving the right side of the loop
        yo = y0 + h // 2
        wire((x, yo) for x in range(x0 + w, width - 4))
    # vertical buses joining the outputs: electrons fan out and collide
    for x in (40, 64):
        y_a = 6 + 5 // 2
        y_b = 46 + 4 // 2
        wire((x, y) for y in range(y_a + 1, y_b))
    # a few dead-end stubs for visual interest
    for x in range(48, 58):
        wire([(x, 20)])
    wire((48, y) for y in range(21, 28))
    return cells
