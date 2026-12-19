"""Command-line interface: ``python3 -m automatalab <command> ...``."""

import argparse
import json
import sys
import time

from . import census as _census
from . import patterns as _patterns
from . import render as _render
from . import rules as _rules
from . import sweep as _sweep
from .engine import Grid, parse_rule, run


def _size(text):
    try:
        w, h = text.lower().split("x")
        w, h = int(w), int(h)
    except ValueError:
        raise argparse.ArgumentTypeError("size must look like 96x64")
    if w < 4 or h < 4 or w * h > 1000000:
        raise argparse.ArgumentTypeError("size out of range (4x4 .. 1M cells)")
    return (w, h)


def _density(text):
    try:
        d = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError("density must be a number")
    if not 0.0 <= d <= 1.0:
        raise argparse.ArgumentTypeError("density must be between 0 and 1, got %s" % text)
    return d


def _count(minimum):
    def parse(text):
        try:
            n = int(text)
        except ValueError:
            raise argparse.ArgumentTypeError("expected an integer, got %r" % text)
        if n < minimum:
            raise argparse.ArgumentTypeError("must be at least %d, got %d" % (minimum, n))
        return n
    return parse


def _rule(text):
    try:
        return parse_rule(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc))


def _load_pattern(spec):
    """Cells and embedded rule (or None) of a named pattern or ``.rle`` file."""
    if spec.lower().endswith(".rle"):
        with open(spec) as fh:
            cells, rule_text = _patterns.parse_rle(fh.read())
        if not cells:
            raise ValueError("%s contains no live cells" % spec)
        return cells, rule_text
    return _patterns.get(spec), None


def _resolve_rule(args):
    """--rule if given, else the rule embedded in an RLE pattern, else Life."""
    if args.rule is not None:
        return args.rule
    if getattr(args, "pattern", None):
        _, rule_text = _load_pattern(args.pattern)
        if rule_text:
            return parse_rule(rule_text)
    return _rules.LIFE


def _initial_grid(args, rule):
    w, h = args.size
    wrap = not args.bounded
    if isinstance(rule, _rules.WireworldRule):
        if args.pattern:
            raise ValueError("--pattern needs a two-state rule; %s always runs the "
                             "built-in clock circuit" % rule.name)
        cells = _patterns.wireworld_clocks(w, h)
        grid = Grid(w, h, wrap)
        for (x, y), s in cells.items():
            if 0 <= x < w and 0 <= y < h:
                grid.set(x, y, s)
        return grid
    if args.pattern:
        cells, _ = _load_pattern(args.pattern)
        pw = max(x for x, _ in cells) + 1
        ph = max(y for _, y in cells) + 1
        if pw > w or ph > h:
            raise ValueError("pattern is %dx%d but the grid is only %dx%d; pass a larger --size"
                             % (pw, ph, w, h))
        return Grid.from_cells(w, h, cells, wrap, offset=((w - pw) // 2, (h - ph) // 2))
    return Grid.random(w, h, args.density, seed=args.seed, wrap=wrap)


def cmd_rules(args):
    print("Registered rules:")
    for line in _rules.describe():
        print("  " + line)
    print("Any B/S rule also works, e.g. B36/S23, b2s, 23/3; Generations rules as B2/S/C3 or /2/3.")
    print("Patterns: " + ", ".join(sorted(_patterns.PATTERNS)))
    return 0


def cmd_run(args):
    rule = args.rule = _resolve_rule(args)
    grid = _initial_grid(args, rule)
    t0 = time.time()
    frames = run(grid, rule, args.gens)
    dt = time.time() - t0
    pops = [f.population() for f in frames]
    print("rule %s  grid %dx%d  %d generations in %.2fs" % (
        rule.notation, grid.width, grid.height, args.gens, dt))
    print("population: start %d  min %d  max %d  final %d" % (
        pops[0], min(pops), max(pops), pops[-1]))
    cyc = _census.detect_cycle(frames[-1], rule, max_generations=args.cycle_check)
    if cyc:
        print("final state enters a cycle of period %d after %d more generations" % (cyc[1], cyc[0]))
    else:
        print("no cycle within %d further generations" % args.cycle_check)
    if args.save_rle:
        if rule.states != 2:
            raise ValueError("--save-rle needs a two-state rule")
        with open(args.save_rle, "w") as fh:
            fh.write(_patterns.to_rle(frames[-1].live_cells(), rule.notation,
                                      "generation %d of a %s run" % (args.gens, rule.name)))
        print("wrote %s (generation %d, %d cells)" % (args.save_rle, args.gens, pops[-1]))
    if args.out:
        size = _render.write_viewer(args.out, [{
            "id": "run", "title": "%s run" % rule.name, "rule": rule, "frames": frames,
            "description": "Command-line run (seed %s)." % args.seed}],
            title="automata-lab: %s" % rule.name)
        print("wrote %s (%.1f KB)" % (args.out, size / 1024.0))
    return 0


def cmd_census(args):
    rule = args.rule or _rules.LIFE
    w, h = args.size
    t0 = time.time()
    tally, stats = _census.soup_census(rule, w, h, args.density, args.seed, args.gens, args.soups,
                                       escape=not args.no_escape)
    if args.json:
        doc = {"rule": rule.notation, "width": w, "height": h, "density": args.density,
               "seed": args.seed, "generations": args.gens, "soups": args.soups,
               "escape": not args.no_escape,
               "objects": dict(tally.most_common()),
               "kinds": stats["kinds"], "periods": dict((str(k), v) for k, v in
                                                        sorted(stats["periods"].items())),
               "escaped": stats["escaped"],
               "ships": dict((k, {"period": v[0], "speed": v[1]})
                             for k, v in sorted(stats["ships"].items())),
               "final_population": stats["final_population"],
               "complexity": _census.complexity(tally, stats)}
        print(json.dumps(doc, indent=2))
        return 0
    print("census: rule %s, %d soup(s) of %dx%d at density %.2f, %d generations (%.1fs)" % (
        rule.notation, args.soups, w, h, args.density, args.gens, time.time() - t0))
    print("final live cells: %d  spaceships caught leaving: %d" % (
        stats["final_population"], stats["escaped"]))
    print("by kind: " + ", ".join("%s=%d" % kv for kv in sorted(stats["kinds"].items())))
    cx = _census.complexity(tally, stats)
    print("complexity: %d objects, %d distinct, entropy %.2f bits, %.0f%% classified, "
          "longest period %d" % (cx["objects"], cx["diversity"], cx["entropy"],
                                 100 * cx["classified"], cx["max_period"]))
    width = max([len(k) for k in tally] + [6])
    for label, n in tally.most_common():
        print("  %-*s %5d" % (width, label, n))
    return 0


def cmd_classify(args):
    rule = _resolve_rule(args)
    cells, _ = _load_pattern(args.pattern)
    c = _census.classify(cells, rule, max_generations=args.gens)
    print("%s under %s: %s (kind=%s, period=%d, displacement=%s, settled after %d gens)" % (
        args.pattern, rule.notation, c.label(), c.kind, c.period, c.displacement, c.settle))
    return 0


def _rule_list(text):
    out = []
    for part in text.split(","):
        if part.strip():
            rule = _rule(part.strip())
            if rule.states != 2:
                raise argparse.ArgumentTypeError("%s is not a two-state rule" % rule.name)
            out.append(rule)
    if not out:
        raise argparse.ArgumentTypeError("no rules given")
    return out


def cmd_sweep(args):
    rules = args.rules or _sweep.random_rules(args.random, args.rule_seed)
    w, h = args.size
    t0 = time.time()
    rows = _sweep.run_sweep(rules, w, h, args.density, args.seed, args.gens, args.soups)
    print("sweep: %d rule(s), %d soup(s) of %dx%d each, %d generations (%.1fs)" % (
        len(rows), args.soups, w, h, args.gens, time.time() - t0))
    print("%-20s %6s %7s %5s %7s %6s %4s %7s %5s" % (
        "rule", "lambda", "objects", "kinds", "entropy", "class%", "maxP", "final", "ships"))
    for r in rows:
        print("%-20s %6.3f %7d %5d %7.2f %6.0f %4d %7d %5d" % (
            r["rule"], r["lambda"], r["objects"], r["diversity"], r["entropy"],
            100 * r["classified"], r["max_period"], r["final_population"], len(r["ships"])))
    found = [r for r in rows if r["ships"]]
    if found:
        print("spaceships found:")
        for r in found:
            print("  %-18s %s" % (r["rule"], ", ".join(r["ships"])))
    if args.csv:
        _sweep.write_csv(args.csv, rows)
        print("wrote %s (%d rows)" % (args.csv, len(rows)))
    if args.svg:
        with open(args.svg, "w", encoding="utf-8") as fh:
            fh.write(_sweep.sweep_svg(rows))
        print("wrote %s" % args.svg)
    return 0


def demo_sims(seed=7):
    """The simulations shipped in the committed viewer.html."""
    sims = []
    # 1. Life soup with a census of what remains.
    soup = Grid.random(128, 96, 0.33, seed=seed, wrap=True, region=(24, 18, 80, 60))
    frames = run(soup, _rules.LIFE, 500)
    tally = {}
    for comp in _census.components(frames[-1].live_cells()):
        label = _census.classify(comp, _rules.LIFE).label()
        tally[label] = tally.get(label, 0) + 1
    census_rows = sorted(tally.items(), key=lambda kv: (-kv[1], kv[0]))
    sims.append({"id": "life-soup", "title": "Life: random soup (B3/S23)", "rule": _rules.LIFE,
                 "frames": frames, "census": census_rows,
                 "description": "80x60 random soup (33%% fill, seed %d) on a 128x96 torus, 500 generations." % seed})
    # 2. Gosper glider gun.
    gun = Grid.from_cells(96, 64, _patterns.get("gosper-gun"), wrap=False, offset=(4, 4))
    sims.append({"id": "gun", "title": "Life: Gosper glider gun", "rule": _rules.LIFE,
                 "frames": run(gun, _rules.LIFE, 300),
                 "description": "Period-30 gun emitting gliders toward a dead border."})
    # 3. HighLife replicator.
    rep = Grid.from_cells(96, 96, _patterns.get("replicator"), wrap=True, offset=(46, 46))
    sims.append({"id": "replicator", "title": "HighLife: replicator (B36/S23)",
                 "rule": _rules.HIGHLIFE, "frames": run(rep, _rules.HIGHLIFE, 200),
                 "description": "The famous HighLife replicator copying itself along a diagonal."})
    # 4. Day & Night.
    dn = Grid.random(96, 96, 0.5, seed=seed + 1, wrap=True)
    sims.append({"id": "daynight", "title": "Day & Night (B3678/S34678)",
                 "rule": _rules.DAY_AND_NIGHT, "frames": run(dn, _rules.DAY_AND_NIGHT, 200),
                 "description": "Symmetric under on/off inversion: blobs of day and night coarsen."})
    # 5. Seeds.
    sd = Grid.random(80, 60, 0.5, seed=seed + 2, wrap=True, region=(36, 26, 8, 8))
    sims.append({"id": "seeds", "title": "Seeds (B2/S)", "rule": _rules.SEEDS,
                 "frames": run(sd, _rules.SEEDS, 60),
                 "description": "No cell survives; an 8x8 seed explodes into chaos."})
    # 6. Brian's Brain (3-state Generations rule).
    bb = Grid.random(80, 80, 0.3, seed=seed + 3, wrap=True, region=(30, 30, 20, 20))
    sims.append({"id": "brain", "title": "Brian's Brain (B2/S/C3)", "rule": _rules.BRIANS_BRAIN,
                 "frames": run(bb, _rules.BRIANS_BRAIN, 120),
                 "description": "Every live cell dies after one step and rests for one more; "
                                "a sparse 20x20 seed throws off ships that collide and multiply."})
    # 7. Wireworld circuit.
    ww = Grid(96, 64, wrap=False)
    for (x, y), s in _patterns.wireworld_clocks(96, 64).items():
        ww.set(x, y, s)
    sims.append({"id": "wireworld", "title": "Wireworld: three clocks", "rule": _rules.WIREWORLD,
                 "frames": run(ww, _rules.WIREWORLD, 240),
                 "description": "Clock loops of periods 22, 32 and 16 drive wires that branch and collide."})
    return sims


def cmd_demo(args):
    t0 = time.time()
    sims = demo_sims(args.seed)
    size = _render.write_viewer(args.out, sims, title="automata-lab viewer")
    for s in sims:
        print("  %-34s %4d frames  final population %d" % (
            s["title"], len(s["frames"]) - 1, s["frames"][-1].population()))
    print("wrote %s (%.1f KB) in %.1fs" % (args.out, size / 1024.0, time.time() - t0))
    return 0


def build_parser():
    p = argparse.ArgumentParser(prog="automatalab", description="Cellular automata laboratory.")
    sub = p.add_subparsers(dest="command")

    sub.add_parser("rules", help="list named rules and patterns").set_defaults(func=cmd_rules)

    r = sub.add_parser("run", help="run a rule and optionally write a viewer")
    r.add_argument("--rule", type=_rule, default=None,
                   help="B/S rule or name (default: the RLE file's rule, else Life)")
    r.add_argument("--size", type=_size, default=(96, 64))
    r.add_argument("--gens", type=_count(0), default=200)
    r.add_argument("--seed", type=int, default=1)
    r.add_argument("--density", type=_density, default=0.3)
    r.add_argument("--pattern", help="named pattern or .rle file instead of a random soup")
    r.add_argument("--bounded", action="store_true", help="dead border instead of a torus")
    r.add_argument("--cycle-check", type=_count(1), default=200)
    r.add_argument("--out", help="write a viewer HTML file")
    r.add_argument("--save-rle", help="write the final generation as an RLE file")
    r.set_defaults(func=cmd_run)

    c = sub.add_parser("census", help="census the debris of random soups")
    c.add_argument("--rule", type=_rule, default=None)
    c.add_argument("--size", type=_size, default=(64, 64))
    c.add_argument("--gens", type=_count(0), default=600)
    c.add_argument("--seed", type=int, default=1)
    c.add_argument("--density", type=_density, default=0.35)
    c.add_argument("--soups", type=_count(1), default=4)
    c.add_argument("--no-escape", action="store_true",
                   help="let spaceships crash into the border instead of catching them")
    c.add_argument("--json", action="store_true", help="print the census as JSON")
    c.set_defaults(func=cmd_census)

    k = sub.add_parser("classify", help="classify a named pattern")
    k.add_argument("pattern", help="named pattern or .rle file")
    k.add_argument("--rule", type=_rule, default=None,
                   help="B/S rule or name (default: the RLE file's rule, else Life)")
    k.add_argument("--gens", type=_count(1), default=512)
    k.set_defaults(func=cmd_classify)

    w = sub.add_parser("sweep", help="census many rules and compare complexity vs lambda")
    w.add_argument("--rules", type=_rule_list,
                   help="comma-separated rules (default: a seeded random sample)")
    w.add_argument("--random", type=_count(1), default=16,
                   help="number of random rules when --rules is not given")
    w.add_argument("--rule-seed", type=int, default=1)
    w.add_argument("--size", type=_size, default=(48, 48))
    w.add_argument("--gens", type=_count(0), default=300)
    w.add_argument("--seed", type=int, default=1)
    w.add_argument("--density", type=_density, default=0.35)
    w.add_argument("--soups", type=_count(1), default=2)
    w.add_argument("--csv", help="also write the table as CSV")
    w.add_argument("--svg", help="also write an entropy / classified-share vs lambda chart")
    w.set_defaults(func=cmd_sweep)

    d = sub.add_parser("demo", help="write the multi-simulation demo viewer")
    d.add_argument("--out", default="viewer.html")
    d.add_argument("--seed", type=int, default=7)
    d.set_defaults(func=cmd_demo)
    return p


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 1
    try:
        return args.func(args)
    except (KeyError, ValueError, TypeError, OSError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
