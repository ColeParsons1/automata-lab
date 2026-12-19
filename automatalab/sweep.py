"""Rule-space sweeps: Langton's lambda and census complexity statistics."""

from math import comb

from .engine import LifeLikeRule

__all__ = ["langton_lambda", "random_rules", "run_sweep", "COLUMNS", "write_csv", "sweep_svg"]


def langton_lambda(rule):
    """Langton's lambda for a two-state outer-totalistic rule.

    Lambda is the fraction of the 2**9 Moore-neighbourhood configurations
    (centre cell plus eight neighbours) whose next state is alive.  A dead
    centre with ``k`` live neighbours is born for ``k`` in B and a live one
    survives for ``k`` in S; each count stands for ``C(8, k)`` configurations.
    Life (B3/S23) has lambda = (56 + 28 + 56) / 512 = 0.2734.
    """
    if not isinstance(rule, LifeLikeRule):
        raise TypeError("lambda is defined here for two-state life-like rules only")
    live = sum(comb(8, k) for k in rule.birth) + sum(comb(8, k) for k in rule.survive)
    return live / 512.0


def random_rules(count, seed=1):
    """``count`` distinct random B/S rules (no B0) spread across lambda.

    Each rule first draws a fill probability q uniformly, then includes every
    birth count 1..8 and survival count 0..8 with probability q, so the sample
    covers sparse and dense rule tables rather than clustering at lambda 0.5.
    """
    import random
    rng = random.Random(seed)
    rules, seen = [], set()
    attempts = 0
    while len(rules) < count and attempts < count * 50:
        attempts += 1
        q = rng.random()
        birth = [k for k in range(1, 9) if rng.random() < q]
        survive = [k for k in range(0, 9) if rng.random() < q]
        rule = LifeLikeRule(birth, survive)
        if rule.notation not in seen:
            seen.add(rule.notation)
            rules.append(rule)
    return rules


def run_sweep(rules, width=48, height=48, density=0.35, seed=1, generations=300,
              soups=2):
    """Census every rule and return one row per rule, sorted by lambda.

    Each row holds ``rule`` (notation), ``lambda``, the census complexity
    fields (objects, diversity, entropy, classified, max_period),
    ``final_population`` and ``ships`` (sorted distinct spaceship labels).  The same soup seeds are used for every rule, so
    rows differ only by the rule.
    """
    from . import census
    rows = []
    done = set()
    for rule in rules:
        if rule.notation in done:      # "seeds" and "B2/S" are the same rule
            continue
        done.add(rule.notation)
        tally, stats = census.soup_census(rule, width, height, density, seed,
                                          generations, soups)
        row = {"rule": rule.notation, "lambda": round(langton_lambda(rule), 4)}
        row.update(census.complexity(tally, stats))
        row["final_population"] = stats["final_population"]
        row["ships"] = sorted(stats["ships"])
        rows.append(row)
    rows.sort(key=lambda r: (r["lambda"], r["rule"]))
    return rows


COLUMNS = ("rule", "lambda", "objects", "diversity", "entropy", "classified",
           "max_period", "final_population", "ships")


def write_csv(path, rows):
    """Write sweep rows as CSV with a header line (columns in COLUMNS order)."""
    import csv
    with open(path, "w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(COLUMNS)
        for r in rows:
            writer.writerow([";".join(r[c]) if c == "ships" else r[c] for c in COLUMNS])


def _esc(text):
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def sweep_svg(rows, title="Census complexity vs Langton's lambda"):
    """Two stacked scatter panels: label entropy and classified share vs lambda.

    Each dot carries a ``<title>`` with the rule and its numbers, so hovering in
    a browser identifies it.  Returns the SVG document as a string.
    """
    W, left, right = 720, 60, 20
    panel_h, top, gap = 200, 40, 50
    pw = W - left - right
    max_entropy = max([r["entropy"] for r in rows] + [1.0])
    panels = [("entropy (bits)", "entropy", max_entropy, "#2f81f7"),
              ("classified share", "classified", 1.0, "#3fb950")]
    H = top + 2 * panel_h + gap + 50
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
           'viewBox="0 0 %d %d" font-family="Helvetica, Arial, sans-serif" font-size="11">'
           % (W, H, W, H),
           '<rect width="100%" height="100%" fill="#ffffff"/>',
           '<text x="%d" y="22" font-size="15" font-weight="bold">%s</text>' % (left, _esc(title)),
           '<text x="%d" y="22" text-anchor="end" fill="#57606a">%d rules</text>'
           % (W - right, len(rows))]
    for p, (label, key, vmax, colour) in enumerate(panels):
        y0 = top + p * (panel_h + gap)
        out.append('<rect x="%d" y="%d" width="%d" height="%d" fill="none" stroke="#d0d7de"/>'
                   % (left, y0, pw, panel_h))
        for i in range(5):
            frac = i / 4.0
            gy = y0 + panel_h - frac * panel_h
            out.append('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="#eaeef2"/>'
                       % (left, left + pw, gy, gy))
            out.append('<text x="%d" y="%.1f" text-anchor="end" fill="#57606a">%s</text>'
                       % (left - 6, gy + 4, ("%.1f" % (frac * vmax)) if vmax > 1 else ("%.2f" % frac)))
            gx = left + frac * pw
            out.append('<text x="%.1f" y="%d" text-anchor="middle" fill="#57606a">%.2f</text>'
                       % (gx, y0 + panel_h + 14, frac))
        out.append('<text x="%d" y="%d" fill="#24292f">%s</text>' % (left + 6, y0 + 14, label))
        for r in rows:
            cx = left + r["lambda"] * pw
            cy = y0 + panel_h - (r[key] / vmax) * panel_h
            out.append('<circle cx="%.1f" cy="%.1f" r="4" fill="%s" fill-opacity="0.75">'
                       '<title>%s  lambda %.3f  objects %d  kinds %d  entropy %.2f  classified %.0f%%</title>'
                       '</circle>' % (cx, cy, colour, _esc(r["rule"]), r["lambda"], r["objects"],
                                      r["diversity"], r["entropy"], 100 * r["classified"]))
    out.append('<text x="%d" y="%d" text-anchor="middle" fill="#24292f">Langton\'s lambda</text>'
               % (left + pw // 2, H - 10))
    out.append("</svg>")
    return "\n".join(out) + "\n"
