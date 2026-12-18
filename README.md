# automata-lab

Cellular automata laboratory: arbitrary B/S rules, Wireworld, pattern census, and a
self-contained HTML canvas viewer. Pure Python 3.9 standard library, no dependencies.

## Overview

automata-lab is a small workbench for playing with cellular automata. It can:

* parse any two-state, outer-totalistic ("Life-like") rule written in B/S notation
  (`B3/S23`, `b36s23`, `23/3`, ...) and run it on a wrapping torus or a dead-bordered grid;
* run the 4-state **Wireworld** automaton for electron/circuit experiments;
* **census** what is left after random soups settle: every debris object is split out,
  run on an unbounded plane, and classified as a still life, oscillator (with period) or
  spaceship (with period and displacement), with well-known Life objects named;
* record a run and write a **single-file `viewer.html`** that replays the generations on a
  canvas with play/pause/step, a scrubber, speed control, a population sparkline, a state
  legend and the census table.

A pre-built [`viewer.html`](viewer.html) with six recorded simulations is committed, so the
repository is viewable straight away.

## Features implemented

| Module | What it does |
| --- | --- |
| `automatalab/engine.py` | `Grid` (bytearray cells, torus or bounded), `LifeLikeRule` (B/S rules), `parse_rule`, `run`, unbounded-plane `step_set` |
| `automatalab/rules.py` | Named rules: Life `B3/S23`, HighLife `B36/S23`, Seeds `B2/S`, Day & Night `B3678/S34678`, 4-state Wireworld |
| `automatalab/patterns.py` | Pattern library (still lifes, oscillators, glider, LWSS, Gosper gun, HighLife replicator, ...), ASCII and standard RLE parsers, a Wireworld clock circuit |
| `automatalab/census.py` | State-hash cycle detection (`detect_cycle` returns transient length and period), translation-normalised classification (still life / oscillator / spaceship / died), orientation-independent naming, object segmentation, seeded soup census |
| `automatalab/render.py` | Delta-encoded frames (changed cells only, base-32 varint gaps) embedded as JSON in a self-contained canvas viewer |
| `automatalab/cli.py` | `rules`, `run`, `census`, `classify`, `demo` subcommands |

Notes on the data format: each frame in `viewer.html` stores only the cells that changed
since the previous frame, so a 500-generation 128x96 Life run costs well under 1 MB. The
committed viewer with six simulations is about 690 KB.

## Requirements

* Python 3.9+ (tested with 3.9.6), standard library only.
* Any modern browser to open the viewer.

## Usage

All commands are run from the repository root.

### List rules and patterns

```
$ python3 -m automatalab rules
Registered rules:
  Life         B3/S23         2 states
  HighLife     B36/S23        2 states
  Seeds        B2/S           2 states
  Day & Night  B3678/S34678   2 states
  Wireworld    Wireworld      4 states
Any B/S rule also works, e.g. B36/S23, b2s, 23/3.
Patterns: acorn, beacon, beehive, blinker, block, boat, glider, gosper-gun, loaf, lwss, pentadecathlon, pond, pulsar, r-pentomino, replicator, ship, toad, tub
```

### Classify a pattern

```
$ python3 -m automatalab classify pentadecathlon
pentadecathlon under B3/S23: pentadecathlon (kind=oscillator, period=15, displacement=(0, 0), settled after 0 gens)
$ python3 -m automatalab classify lwss
lwss under B3/S23: lwss (kind=spaceship, period=4, displacement=(-2, 0), settled after 0 gens)
```

### Run any rule (optionally writing a viewer)

```
$ python3 -m automatalab run --rule B36/S23 --size 96x64 --gens 300 --seed 3
rule B36/S23  grid 96x64  300 generations in 0.56s
population: start 1835  min 456  max 2167  final 527
no cycle within 200 further generations
```

Add `--out myrun.html` to record the run into a viewer, `--pattern glider` (or a path to an
`.rle` file) to start from a pattern instead of a random soup, and `--bounded` for a dead
border instead of a torus.

### Soup census

```
$ python3 -m automatalab census --rule B3/S23 --size 64x64 --soups 4 --seed 1
census: rule B3/S23, 4 soup(s) of 64x64 at density 0.35, 600 generations (1.8s)
final live cells: 563
by kind: died=1, oscillator=19, still life=61, unknown=2
  block                       29
  beehive                     19
  loaf                        10
  blinker                      9
  P2 oscillator (12 cells)     5
  unknown                      2
  P2 oscillator (55 cells)     2
  boat                         1
  P2 oscillator (6 cells)      1
  P2 oscillator (9 cells)      1
  died                         1
  P2 oscillator (16 cells)     1
  still life (8 cells)         1
  still life (7 cells)         1
```

Objects closer than two cells are grouped, so pairs of blinkers show up as larger P2
oscillators; "unknown" means the object had not repeated within 256 generations (for
example a still-active region or escaping gliders).

### Build the demo viewer

```
$ python3 -m automatalab demo --out viewer.html
  Life: random soup (B3/S23)          500 frames  final population 815
  Life: Gosper glider gun             300 frames  final population 75
  HighLife: replicator (B36/S23)      200 frames  final population 52
  Day & Night (B3678/S34678)          200 frames  final population 4959
  Seeds (B2/S)                         60 frames  final population 838
  Wireworld: three clocks             240 frames  final population 401
wrote viewer.html (690.9 KB) in 7.4s
```

## Viewing in a browser

```
python3 -m http.server 8000
```

then open <http://localhost:8000/viewer.html>. Pick a simulation from the drop-down, then
use Play/Pause, the step buttons, the scrubber and the speed slider (keyboard: space,
left/right arrows, Home). The side panel shows the rule, generation, population sparkline,
the colour legend, and for the Life soup the census of the final debris. The file is fully
self-contained, so opening it directly from disk also works.

## Library example

```python
from automatalab import Grid, parse_rule, run
from automatalab import census, patterns

rule = parse_rule("B3/S23")
g = Grid.from_cells(20, 20, patterns.get("glider"), offset=(2, 2))
frames = run(g, rule, 8)
print(frames[-1].population())                     # 5
print(census.classify(patterns.get("glider"), rule))
# Classification('spaceship', period=4, displacement=(1, 1), name='glider')
blinker = Grid.from_cells(7, 7, patterns.get("blinker"), offset=(2, 3))
print(census.detect_cycle(blinker, rule))          # (0, 2): cycle from gen 0, period 2
```

## Tests

```
$ python3 -m unittest discover -s tests -v
...
Ran 42 tests in 0.470s

OK
```

The suite covers rule parsing (all notations, error cases), blinker period 2, glider
displacement of (1, 1) per 4 generations, torus wrap-around, grid vs. unbounded-plane
agreement, the HighLife replicator, Wireworld electron propagation, census classification
of every library object, seeded determinism, and lossless frame encoding.

## Roadmap

* Generations-style multi-state rules (`B2/S/C3`, Brian's Brain) and non-totalistic
  (Hensel) isotropic rules.
* HashLife-style quadtree engine for very large grids and long runs.
* Automatic spaceship search (lifelike rule sweeps with census-based detection).
* Continuous automata (Lenia / SmoothLife) on a float grid.
* Viewer: zoom/pan, click-to-edit cells, export a frame as PNG.

## License

MIT; see [LICENSE](LICENSE).
