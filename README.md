# automata-lab

Cellular automata laboratory: arbitrary B/S rules, Wireworld, pattern census, and a
self-contained HTML canvas viewer. Pure Python 3.9 standard library, no dependencies.

## The hard system

The core engine is the **rule-space census**: running arbitrary B/S rules
at scale and automatically *classifying* the emergent structure they leave
behind — still lifes, oscillators with their periods, and spaceships
detected by pattern hashing plus displacement. The hard problem is
*automatic discovery of emergent structure*: the census must find Life's
gliders and blinkers in settled random soups unaided, with no human
telling it what to look for.

**How it is scored** — run the suite:

```
python3 -m unittest discover -s tests -v
```

- Classification correctness: blinker must classify as
  `oscillator, period=2`, the glider as `spaceship, period=4,
  displacement=(1, 1)`, and every pattern in the library must classify
  correctly; runs must be deterministic under a seed; torus and
  unbounded-plane stepping must agree. All 90 tests pass in about 3 s as
  of the last run.
- Unaided discovery, measured on the census benchmark
  (`python3 -m automatalab census`): a seeded 96x96 Life soup census
  finds gliders *by name* with no supervision (last run, seed 2: two
  gliders; seed 42 on 64x64: 13 blinkers, 47 blocks, 25 beehives, plus
  boats/loaves/tubs/ponds/ships — every one identified, not just
  counted).
- Scale: Life-like rules step the whole grid as one packed Python
  integer (bit-sliced neighbour adders), sustaining **~95 million
  cell-updates/second** (256x192 grid, 100 generations in 0.05 s, Apple
  Silicon, pure Python; the earlier per-cell loop managed 2.4 million on
  the same run). A 3-soup 96x64 census at 600 generations per soup
  completes in ~0.8 s (was ~2.0 s), now dominated by classification.

The bar for future work: reproduce the complexity-vs-Langton's-lambda
curve across a rule sweep — census statistics (object count, diversity,
period distribution) must trace the classic low/high-lambda trough as
lambda varies. The sweep itself now exists (`python3 -m automatalab
sweep`, committed chart below): in a 40-rule seeded sample every rule
with structured debris has lambda below 0.45, and every rule above 0.5
ends as one unclassifiable active region. Sampling densely enough to
resolve the transition is the next milestone.

![entropy and classified share against lambda for 40 random rules](sweep.svg)

## Overview

automata-lab is a small workbench for playing with cellular automata. It can:

* parse any two-state, outer-totalistic ("Life-like") rule written in B/S notation
  (`B3/S23`, `b36s23`, `23/3`, ...) and run it on a wrapping torus or a dead-bordered grid;
* run the 4-state **Wireworld** automaton for electron/circuit experiments;
* run multi-state **Generations** rules (`B2/S/C3` Brian's Brain, Golly's `/2/3` form, up to
  64 states) where cells that stop surviving pass through dying states before going dead;
* **census** what is left after random soups settle: every debris object is split out,
  run on an unbounded plane, and classified as a still life, oscillator (with period) or
  spaceship (with period and displacement), with well-known Life objects named;
* record a run and write a **single-file `viewer.html`** that replays the generations on a
  canvas with play/pause/step, a scrubber, speed control, a population sparkline, a state
  legend and the census table.

A pre-built [`viewer.html`](viewer.html) with seven recorded simulations is committed, so the
repository is viewable straight away.

## Features implemented

| Module | What it does |
| --- | --- |
| `automatalab/engine.py` | `Grid` (bytearray cells, torus or bounded), `LifeLikeRule` (B/S rules), `parse_rule`, `run`, unbounded-plane `step_set` |
| `automatalab/rules.py` | Named rules: Life `B3/S23`, HighLife `B36/S23`, Seeds `B2/S`, Day & Night `B3678/S34678`, 4-state Wireworld, and multi-state Generations rules (`GenerationsRule`, Brian's Brain `B2/S/C3`, Star Wars `B2/S345/C4`) |
| `automatalab/patterns.py` | Pattern library (still lifes, oscillators, glider, LWSS, Gosper gun, HighLife replicator, ...), ASCII and standard RLE parsers, an RLE writer (`to_rle`), a Wireworld clock circuit |
| `automatalab/census.py` | Escaping-spaceship capture at the dead border, state-hash cycle detection (`detect_cycle` returns transient length and period), translation-normalised classification (still life / oscillator / spaceship / died), orientation-independent naming, object segmentation, seeded soup census |
| `automatalab/render.py` | Delta-encoded frames (changed cells only, base-32 varint gaps) embedded as JSON in a self-contained canvas viewer |
| `automatalab/sweep.py` | Langton's lambda for B/S rules, seeded random rule samples, and `run_sweep` (one census per rule, sorted by lambda) |
| `automatalab/cli.py` | `rules`, `run`, `census`, `classify`, `sweep`, `demo` subcommands |

Notes on the data format: each frame in `viewer.html` stores only the cells that changed
since the previous frame, so a 500-generation 128x96 Life run costs well under 1 MB. The
committed viewer with seven simulations is about 785 KB.

## Requirements

* Python 3.9+ (tested with 3.9.6), standard library only.
* Any modern browser to open the viewer.

## Usage

All commands are run from the repository root.

### List rules and patterns

```
$ python3 -m automatalab rules
Registered rules:
  Life           B3/S23         2 states  lambda 0.273
  HighLife       B36/S23        2 states  lambda 0.328
  Seeds          B2/S           2 states  lambda 0.055
  Day & Night    B3678/S34678   2 states  lambda 0.500
  Wireworld      Wireworld      4 states
  Brian's Brain  B2/S/C3        3 states
  Star Wars      B2/S345/C4     4 states
Any B/S rule also works, e.g. B36/S23, b2s, 23/3; Generations rules as B2/S/C3 or /2/3.
Patterns: acorn, beacon, beehive, blinker, block, boat, glider, gosper-gun, loaf, lwss, pentadecathlon, pond, pulsar, r-pentomino, replicator, ship, toad, tub
```

`lambda` is Langton's lambda: a dead cell with k live neighbours is born when k is in B and
a live one survives when k is in S, each count covering C(8, k) of the 512 neighbourhood
configurations, so Life scores (56 + 28 + 56) / 512.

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
rule B36/S23  grid 96x64  300 generations in 0.02s
population: start 1835  min 456  max 2167  final 527
no cycle within 200 further generations
```

`--save-rle final.rle` writes the last generation as standard RLE (with the rule in the
header), so a settled result can be reloaded or opened in Golly:

```
$ python3 -m automatalab run --pattern r-pentomino --size 160x120 --gens 1103 --bounded --save-rle final.rle
rule B3/S23  grid 160x120  1103 generations in 0.17s
population: start 5  min 5  max 314  final 110
final state enters a cycle of period 2 after 0 more generations
wrote final.rle (generation 1103, 110 cells)
```

Add `--out myrun.html` to record the run into a viewer, `--pattern glider` (or a path to an
`.rle` file) to start from a pattern instead of a random soup, and `--bounded` for a dead
border instead of a torus. `classify` accepts an `.rle` path too. When an RLE header names a
rule (`x = 5, y = 4, rule = B36/S23`) that rule is used unless `--rule` is given, and a
pattern that does not fit the grid is refused rather than wrapped.

### Soup census

```
$ python3 -m automatalab census --rule B3/S23 --size 64x64 --soups 4 --seed 1
census: rule B3/S23, 4 soup(s) of 64x64 at density 0.35, 600 generations (0.8s)
final live cells: 547  spaceships caught leaving: 4
by kind: died=1, oscillator=19, spaceship=4, still life=57, unknown=2
complexity: 80 objects, 13 distinct, entropy 2.82 bits, 96% classified, longest period 4
  block                       25
  beehive                     19
  loaf                        10
  blinker                      9
  P2 oscillator (12 cells)     5
  glider                       4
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

The complexity line is what rule sweeps compare: classified objects, distinct labels,
Shannon entropy of the label distribution, the share of objects that settled into a known
kind, and the longest period found.

Soups run on a dead-bordered grid, and a glider that reaches a dead border turns into a
block. Every 16 generations the census therefore looks for small objects in the outer 12
cells that classify as spaceships heading outwards, records them and removes them before
they hit the wall: the 4 gliders above were caught this way. `--no-escape` turns this off.
`--json` prints the same census as a JSON document (`objects`, `kinds`, `periods`,
`escaped`, `ships`, `final_population`, `complexity`, plus the run parameters); for example
`census --size 64x64 --soups 2 --seed 4 --json` reports `"ships": {"glider": {"period": 4,
"speed": "c/4"}}` and `"complexity": {"objects": 30, "diversity": 7, ...}`.
Objects closer than two cells are grouped, so pairs of blinkers show up as larger P2
oscillators; "unknown" means the object had not repeated within 256 generations (for
example a still-active region or escaping gliders).

### Rule sweep: complexity against lambda

```
$ python3 -m automatalab sweep --rules life,highlife,seeds,daynight,B36/S125,B3/S12345,B368/S245
sweep: 7 rule(s), 2 soup(s) of 48x48 each, 300 generations (4.8s)
rule                 lambda objects kinds entropy class% maxP   final ships
B2/S                  0.055       3     1    0.00     12    2     935     0
B3/S23                0.273      17     8    2.60    100    4      93     1
B36/S23               0.328      13     5    2.10     87    2     119     0
B36/S125              0.344      16     5    1.88     89    0     235     0
B368/S245             0.467       3     3    1.58    100    4      13     0
B3678/S34678          0.500       4     4    2.00    100   16      25     0
B3/S12345             0.535       0     0    0.00      0    0    2263     0
spaceships found:
  B3/S23             glider
```

Every rule gets the same seeded soups, so rows differ only by the rule. Without `--rules`
the sweep draws `--random N` rules (seeded by `--rule-seed`) whose tables range from nearly
empty to nearly full. Exploding rules such as Seeds and B3/S12345 leave one huge active
region, which shows up as a low classified share and zero objects.
The `ships` column counts distinct spaceships, listed by name or speed below the table;
`--random 60 --rule-seed 7 --soups 3` turns up c-speed 4-cell ships in B2/S7 and B27/S58.
`--svg sweep.svg` draws the chart committed as [`sweep.svg`](sweep.svg), made with
`python3 -m automatalab sweep --random 40 --rule-seed 2 --svg sweep.svg` (13.5 s); hover a dot
for its rule. Add `--csv sweep.csv` to save the table (columns `rule, lambda, objects, diversity, entropy,
classified, max_period, final_population, ships`; ships are `;`-separated) for plotting elsewhere.



```
$ python3 -m automatalab demo --out viewer.html
  Life: random soup (B3/S23)          500 frames  final population 815
  Life: Gosper glider gun             300 frames  final population 75
  HighLife: replicator (B36/S23)      200 frames  final population 52
  Day & Night (B3678/S34678)          200 frames  final population 4959
  Seeds (B2/S)                         60 frames  final population 838
  Brian's Brain (B2/S/C3)             120 frames  final population 229
  Wireworld: three clocks             240 frames  final population 401
wrote viewer.html (784.6 KB) in 3.7s
```

## Viewing in a browser

```
python3 -m http.server 8000
```

then open <http://localhost:8000/viewer.html>. Pick a simulation from the drop-down, then
use Play/Pause, the step buttons, the scrubber and the speed slider (keyboard: space,
left/right arrows, Home). The zoom menu (or <kbd>+</kbd>/<kbd>-</kbd>) switches between
"fit" and fixed 1x-16x pixel scales; when the board is larger than the stage, scroll it to
pan. The PNG button saves the current frame at the on-screen scale with crisp pixels
(e.g. `life-soup-gen2.png`, 768x576 for the 128x96 soup at fit zoom). The side panel shows the rule, generation, population sparkline,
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
Ran 90 tests in 3.189s

OK
```

The suite covers rule parsing (all notations, error cases), blinker period 2, glider
displacement of (1, 1) per 4 generations, torus wrap-around, grid vs. unbounded-plane
agreement, the HighLife replicator, Wireworld electron propagation, census classification
of every library object, seeded determinism, lossless frame encoding (up to 25 states),
the bit-parallel step against a cell-by-cell reference, Generations rules, escaping
spaceships, lambda and sweeps, RLE round trips, and the CLI's output and error handling.

## Roadmap

Most milestones attack the hard problem — automatic discovery of emergent
structure at rule-space scale:

* **Langton's-lambda sweep**: for every B/S rule in a sweep, compute
      lambda, run seeded soup censuses, and plot census complexity
      (object diversity, period distribution) against lambda — the
      headline target is reproducing the classic complexity curve
* **Census coverage**: escaping spaceships are now caught at the border;
      next, raise the share of objects classified (kill the `unknown`
      bucket) via longer detection windows
* **Automatic spaceship search**: sweeps already list every distinct
      spaceship their censuses meet; next, dedicated search soups
      (small, sparse, many seeds) to find rarer ships per rule
* **Throughput**: the bit-parallel step is done (40x, identical
      results); next is a HashLife-style quadtree engine for very large
      grids and long runs
* Non-totalistic (Hensel) isotropic rules, and census support for
  Generations rules (they run and record already) — widening the rule
  space the census can sweep
* Continuous automata (Lenia / SmoothLife) on a float grid.
* Viewer: click-to-edit cells and re-run from the edited frame.

## License

MIT; see [LICENSE](LICENSE).
