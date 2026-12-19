import unittest

from automatalab import Grid, LifeLikeRule, parse_rule, run, step_set
from automatalab import LIFE, HIGHLIFE, SEEDS, DAY_AND_NIGHT, WIREWORLD, BRIANS_BRAIN, STAR_WARS
from automatalab import patterns


class RuleParsingTests(unittest.TestCase):
    def test_bs_notation(self):
        r = parse_rule("B3/S23")
        self.assertEqual(r.birth, frozenset([3]))
        self.assertEqual(r.survive, frozenset([2, 3]))
        self.assertEqual(r, LIFE)

    def test_compact_and_lowercase(self):
        self.assertEqual(parse_rule("b36s23"), HIGHLIFE)
        self.assertEqual(parse_rule("B3678/S34678"), DAY_AND_NIGHT)

    def test_empty_survival(self):
        r = parse_rule("B2/S")
        self.assertEqual(r.survive, frozenset())
        self.assertEqual(r, SEEDS)

    def test_survival_first_forms(self):
        self.assertEqual(parse_rule("S23/B3"), LIFE)
        self.assertEqual(parse_rule("23/3"), LIFE)
        self.assertEqual(parse_rule("23/36"), HIGHLIFE)

    def test_named_rules(self):
        self.assertIs(parse_rule("Life"), LIFE)
        self.assertIs(parse_rule("day & night"), DAY_AND_NIGHT)
        self.assertIs(parse_rule("wireworld"), WIREWORLD)

    def test_notation_round_trip(self):
        for text in ("B3/S23", "B36/S23", "B2/S", "B3678/S34678", "B1357/S1357"):
            self.assertEqual(parse_rule(text).notation, text)

    def test_rejects_garbage(self):
        for bad in ("", "B9/S23", "hello", "B3/S2x", "S23"):
            with self.assertRaises(ValueError, msg=bad):
                parse_rule(bad)

    def test_rejects_b0(self):
        with self.assertRaises(ValueError):
            LifeLikeRule("0", "")


class LifeDynamicsTests(unittest.TestCase):
    def test_blinker_alternates(self):
        g = Grid.from_cells(5, 5, [(1, 2), (2, 2), (3, 2)])
        g1 = LIFE.step(g)
        self.assertEqual(sorted(g1.live_cells()), [(2, 1), (2, 2), (2, 3)])
        self.assertEqual(LIFE.step(g1), g)

    def test_block_is_still(self):
        g = Grid.from_cells(6, 6, patterns.get("block"), offset=(2, 2))
        self.assertEqual(LIFE.step(g), g)

    def test_glider_moves_one_diagonal_per_four_generations(self):
        g = Grid.from_cells(20, 20, patterns.get("glider"), offset=(3, 3))
        frames = run(g, LIFE, 8)
        start = set(frames[0].live_cells())
        self.assertEqual(set(frames[4].live_cells()), set((x + 1, y + 1) for x, y in start))
        self.assertEqual(set(frames[8].live_cells()), set((x + 2, y + 2) for x, y in start))

    def test_glider_wraps_on_torus(self):
        g = Grid.from_cells(8, 8, patterns.get("glider"))
        frames = run(g, LIFE, 32)  # 8 diagonal steps on an 8x8 torus
        self.assertEqual(frames[32], frames[0])
        self.assertEqual(frames[32].population(), 5)

    def test_bounded_grid_kills_at_edge(self):
        g = Grid.from_cells(6, 6, patterns.get("glider"), wrap=False)
        frames = run(g, LIFE, 40)
        self.assertNotEqual(frames[-1].population(), 5)

    def test_unbounded_set_step_matches_grid(self):
        cells = set(patterns.get("r-pentomino"))
        g = Grid.from_cells(80, 80, cells, offset=(38, 38))
        live = set((x + 38, y + 38) for x, y in cells)
        for _ in range(30):
            g = LIFE.step(g)
            live = step_set(live, LIFE)
        self.assertEqual(set(g.live_cells()), live)

    def test_seeded_soup_is_deterministic(self):
        a = run(Grid.random(40, 30, 0.35, seed=42), LIFE, 50)[-1]
        b = run(Grid.random(40, 30, 0.35, seed=42), LIFE, 50)[-1]
        c = run(Grid.random(40, 30, 0.35, seed=43), LIFE, 50)[-1]
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)

    def test_highlife_replicator_copies(self):
        g = Grid.from_cells(64, 64, patterns.get("replicator"), offset=(30, 30))
        pops = [f.population() for f in run(g, HIGHLIFE, 12)]
        self.assertEqual(pops[0], 12)
        self.assertEqual(pops[12], 24)  # two copies after 12 generations

    def test_seeds_has_no_survivors(self):
        g = Grid.from_cells(10, 10, [(4, 4), (5, 4)])
        g1 = SEEDS.step(g)
        self.assertEqual(g1.get(4, 4), 0)
        self.assertEqual(sorted(g1.live_cells()), [(4, 3), (4, 5), (5, 3), (5, 5)])


def _reference_step(grid, rule):
    """Cell-by-cell neighbour counting, the definition the fast step must match."""
    w, h = grid.width, grid.height
    out = Grid(w, h, grid.wrap)
    for y in range(h):
        for x in range(w):
            n = 0
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if dx or dy:
                        nx, ny = x + dx, y + dy
                        if grid.wrap:
                            n += grid.cells[(ny % h) * w + nx % w]
                        elif 0 <= nx < w and 0 <= ny < h:
                            n += grid.cells[ny * w + nx]
            alive = grid.cells[y * w + x]
            if (alive and n in rule.survive) or (not alive and n in rule.birth):
                out.cells[y * w + x] = 1
    return out


class FastStepTests(unittest.TestCase):
    RULES = ["B3/S23", "B36/S23", "B2/S", "B3678/S34678", "B1/S012345678",
             "B12345678/S0", "B8/S8", "B45/S0"]

    def test_matches_reference_on_random_grids(self):
        for i, (w, h) in enumerate([(1, 1), (1, 5), (2, 2), (3, 7), (5, 3),
                                    (17, 11), (32, 9)]):
            for wrap in (True, False):
                for j, text in enumerate(self.RULES):
                    rule = parse_rule(text)
                    g = Grid.random(w, h, 0.45, seed=100 * i + j, wrap=wrap)
                    for _ in range(3):
                        expect = _reference_step(g, rule)
                        g = rule.step(g)
                        self.assertEqual(g, expect, (w, h, wrap, text))

    def test_full_board_counts_eight(self):
        g = Grid(6, 6, wrap=True, cells=b"\x01" * 36)
        self.assertEqual(parse_rule("B/S8").step(g).population(), 36)
        self.assertEqual(LIFE.step(g).population(), 0)


def _reference_generations(grid, rule):
    w, h, C = grid.width, grid.height, rule.states
    out = Grid(w, h, grid.wrap)
    for y in range(h):
        for x in range(w):
            n = 0
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if (dx or dy):
                        nx, ny = x + dx, y + dy
                        if grid.wrap:
                            n += grid.cells[(ny % h) * w + nx % w] == 1
                        elif 0 <= nx < w and 0 <= ny < h:
                            n += grid.cells[ny * w + nx] == 1
            v = grid.cells[y * w + x]
            if v == 0:
                nv = 1 if n in rule.birth else 0
            elif v == 1:
                nv = 1 if n in rule.survive else 2
            else:
                nv = v + 1 if v + 1 < C else 0
            out.cells[y * w + x] = nv
    return out


class GenerationsTests(unittest.TestCase):
    def test_parse_forms(self):
        self.assertIs(parse_rule("brian's brain"), BRIANS_BRAIN)
        self.assertEqual(parse_rule("B2/S/C3"), BRIANS_BRAIN)
        self.assertEqual(parse_rule("/2/3"), BRIANS_BRAIN)
        self.assertEqual(parse_rule("345/2/4"), STAR_WARS)
        self.assertEqual(parse_rule("B3/S23/C2"), LIFE)
        self.assertEqual(parse_rule("B2/S345/C4").notation, "B2/S345/C4")
        for bad in ("B2/S/C1", "B2/S/C99", "B0/S/C3"):
            with self.assertRaises(ValueError, msg=bad):
                parse_rule(bad)

    def test_brians_brain_cell_cycle(self):
        g = Grid.from_cells(8, 8, [(3, 3), (4, 3)])
        g1 = BRIANS_BRAIN.step(g)
        self.assertEqual((g1.get(3, 3), g1.get(4, 3)), (2, 2))     # alive -> dying
        self.assertEqual(g1.population(1), 4)                      # births above and below
        g2 = BRIANS_BRAIN.step(g1)
        self.assertEqual((g2.get(3, 3), g2.get(4, 3)), (0, 0))     # dying -> dead

    def test_dying_cells_are_not_reborn(self):
        g = Grid(5, 5, wrap=False)
        g.set(2, 2, 2)
        g.set(1, 1, 1)
        g.set(3, 1, 1)
        self.assertEqual(BRIANS_BRAIN.step(g).get(2, 2), 0)

    def test_matches_reference(self):
        import random
        rng = random.Random(4)
        for text in ("B2/S/C3", "B2/S345/C4", "B3/S23/C8", "B34/S1/C25"):
            rule = parse_rule(text)
            for wrap in (True, False):
                g = Grid(19, 13, wrap, bytes(rng.choice([0, 0, 1] + list(range(rule.states)))
                                             for _ in range(19 * 13)))
                for _ in range(4):
                    expect = _reference_generations(g, rule)
                    g = rule.step(g)
                    self.assertEqual(g, expect, (text, wrap))

    def test_palette_and_names_cover_every_state(self):
        r = parse_rule("B2/S/C10")
        self.assertEqual(len(r.palette), 10)
        self.assertEqual(len(r.state_names), 10)
        self.assertEqual(r.state_names[-1], "dying 8")


class WireworldTests(unittest.TestCase):
    def test_electron_travels_along_wire(self):
        g = Grid(10, 3, wrap=False)
        for x in range(10):
            g.set(x, 1, 3)
        g.set(1, 1, 1)  # head
        g.set(0, 1, 2)  # tail
        g1 = WIREWORLD.step(g)
        self.assertEqual([g1.get(x, 1) for x in range(4)], [3, 2, 1, 3])
        g2 = WIREWORLD.step(g1)
        self.assertEqual([g2.get(x, 1) for x in range(5)], [3, 3, 2, 1, 3])

    def test_three_heads_do_not_trigger(self):
        g = Grid(5, 5, wrap=False)
        g.set(2, 2, 3)
        for x in (1, 2, 3):
            g.set(x, 1, 1)
        self.assertEqual(WIREWORLD.step(g).get(2, 2), 3)

    def test_clock_loop_is_periodic(self):
        g = Grid(96, 64, wrap=False)
        for (x, y), s in patterns.wireworld_clocks().items():
            g.set(x, y, s)
        frames = run(g, WIREWORLD, 5)
        self.assertTrue(all(f.population(1) >= 3 for f in frames))
        self.assertEqual(frames[0].population(), frames[5].population())


class PatternParsingTests(unittest.TestCase):
    def test_rle_glider(self):
        cells, rule = patterns.parse_rle("#N Glider\nx = 3, y = 3, rule = B3/S23\nbo$2bo$3o!")
        self.assertEqual(rule, "B3/S23")
        self.assertEqual(sorted(cells), sorted(patterns.get("glider")))

    def test_rle_ignores_whitespace_between_tags(self):
        cells, _ = patterns.parse_rle("x = 3, y = 3\nb o $2b o\t$ 3o !")
        self.assertEqual(sorted(cells), sorted(patterns.get("glider")))

    def test_rle_drops_bounded_grid_suffix(self):
        _, rule = patterns.parse_rle("x = 3, y = 3, rule = B3/S23:T40,30\nbo$2bo$3o!")
        self.assertEqual(rule, "B3/S23")
        self.assertEqual(parse_rule(rule), LIFE)

    def test_rle_writer_round_trips_every_library_pattern(self):
        for name in patterns.PATTERNS:
            cells = patterns.get(name)
            text = patterns.to_rle(cells, "B3/S23")
            back, rule = patterns.parse_rle(text)
            self.assertEqual(sorted(back), sorted(cells), name)
            self.assertEqual(rule, "B3/S23")
            self.assertTrue(all(len(line) <= 70 for line in text.splitlines()), name)

    def test_rle_writer_gun_matches_published_rle(self):
        text = patterns.to_rle(patterns.get("gosper-gun"), width=1000)
        self.assertIn("24bo$22bobo$12b2o6b2o12b2o$11bo3bo4b2o12b2o$2o8bo5bo3b2o$"
                      "2o8bo3bob2o4bobo$10bo5bo7bo$11bo3bo$12b2o!", text)

    def test_rle_writer_blank_rows_and_offsets(self):
        text = patterns.to_rle([(5, 7), (5, 10)])
        self.assertEqual(text, "x = 1, y = 4\no3$o!\n")
        self.assertEqual(patterns.to_rle([]), "x = 0, y = 0\n!\n")

    def test_unknown_pattern(self):
        with self.assertRaises(KeyError):
            patterns.get("no-such-thing")


if __name__ == "__main__":
    unittest.main()
