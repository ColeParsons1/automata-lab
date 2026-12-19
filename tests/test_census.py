import unittest

from automatalab import Grid, LIFE, HIGHLIFE
from automatalab import census, patterns


class CycleDetectionTests(unittest.TestCase):
    def test_blinker_period_two(self):
        g = Grid.from_cells(7, 7, patterns.get("blinker"), offset=(2, 3))
        self.assertEqual(census.detect_cycle(g, LIFE), (0, 2))

    def test_block_period_one(self):
        g = Grid.from_cells(6, 6, patterns.get("block"), offset=(2, 2))
        self.assertEqual(census.detect_cycle(g, LIFE), (0, 1))

    def test_pulsar_period_three(self):
        g = Grid.from_cells(19, 19, patterns.get("pulsar"), offset=(3, 3))
        self.assertEqual(census.detect_cycle(g, LIFE), (0, 3))

    def test_transient_then_cycle(self):
        # the "pre-block" L-tromino becomes a block after one generation
        g = Grid.from_cells(6, 6, [(2, 2), (3, 2), (2, 3)])
        self.assertEqual(census.detect_cycle(g, LIFE), (1, 1))

    def test_no_cycle_within_budget(self):
        g = Grid.from_cells(40, 40, patterns.get("glider"))
        self.assertIsNone(census.detect_cycle(g, LIFE, max_generations=20))


class ClassifyTests(unittest.TestCase):
    def check(self, name, kind, period, disp=(0, 0)):
        c = census.classify(patterns.get(name), LIFE)
        self.assertEqual(c.kind, kind, name)
        self.assertEqual(c.period, period, name)
        self.assertEqual(c.displacement, disp, name)
        self.assertEqual(c.name, name)

    def test_still_lifes(self):
        for name in ("block", "beehive", "loaf", "boat", "tub", "ship", "pond"):
            self.check(name, "still life", 1)

    def test_oscillators(self):
        self.check("blinker", "oscillator", 2)
        self.check("toad", "oscillator", 2)
        self.check("beacon", "oscillator", 2)
        self.check("pulsar", "oscillator", 3)
        self.check("pentadecathlon", "oscillator", 15)

    def test_spaceships(self):
        self.check("glider", "spaceship", 4, (1, 1))
        c = census.classify(patterns.get("lwss"), LIFE)
        self.assertEqual((c.kind, c.period), ("spaceship", 4))
        self.assertEqual(abs(c.displacement[0]) + abs(c.displacement[1]), 2)

    def test_names_are_orientation_independent(self):
        glider = patterns.get("glider")
        rotated = [(-y, x) for x, y in glider]
        self.assertEqual(census.classify(rotated, LIFE).name, "glider")

    def test_died(self):
        self.assertEqual(census.classify([(0, 0), (1, 0)], LIFE).kind, "died")
        self.assertEqual(census.classify([], LIFE).kind, "died")

    def test_names_only_for_life(self):
        c = census.classify(patterns.get("block"), HIGHLIFE)
        self.assertEqual(c.kind, "still life")
        self.assertIsNone(c.name)
        self.assertEqual(c.label(), "still life (4 cells)")


class SpeedLabelTests(unittest.TestCase):
    def test_lwss_is_half_c_not_quarter(self):
        # HighLife has no names, so the generic label is used.
        c = census.classify(patterns.get("lwss"), HIGHLIFE)
        self.assertEqual(c.kind, "spaceship")
        self.assertEqual(c.speed(), "c/2")
        self.assertTrue(c.label().startswith("c/2 spaceship"), c.label())

    def test_glider_is_quarter_c(self):
        c = census.classify(patterns.get("glider"), HIGHLIFE)
        self.assertEqual(c.speed(), "c/4")

    def test_reduced_fractions(self):
        C = census.Classification
        self.assertEqual(C("spaceship", 5, (2, 0)).speed(), "2c/5")
        self.assertEqual(C("spaceship", 6, (0, -2)).speed(), "c/3")
        self.assertEqual(C("spaceship", 1, (1, 0)).speed(), "c")
        self.assertEqual(C("still life", 1).speed(), "0")


class ComponentTests(unittest.TestCase):
    def test_separates_distant_objects(self):
        a = patterns.get("block")
        b = [(x + 10, y) for x, y in patterns.get("blinker")]
        groups = census.components(a + b)
        self.assertEqual(sorted(len(g) for g in groups), [3, 4])

    def test_soup_census_is_seeded(self):
        t1, s1 = census.soup_census(LIFE, 40, 40, 0.35, seed=5, generations=300, soups=1)
        t2, s2 = census.soup_census(LIFE, 40, 40, 0.35, seed=5, generations=300, soups=1)
        self.assertEqual(t1, t2)
        self.assertEqual(s1, s2)
        self.assertGreater(sum(t1.values()), 0)


class SoupShapeTests(unittest.TestCase):
    def test_wide_short_grid_still_gets_a_soup(self):
        # the soup margin used to be width // 4 on both axes, which left no rows here
        tally, stats = census.soup_census(LIFE, 96, 16, 0.35, seed=1, generations=0)
        self.assertGreater(stats["final_population"], 80)  # ~0.35 of 48x8

    def test_soup_stays_in_the_middle_half(self):
        tally, stats = census.soup_census(LIFE, 16, 96, 1.0, seed=1, generations=0)
        self.assertEqual(stats["final_population"], 8 * 48)


class EscapeTests(unittest.TestCase):
    def grid(self):
        g = Grid.from_cells(48, 48, patterns.get("glider"), wrap=False, offset=(20, 20))
        for x, y in patterns.get("block"):
            g.set(x + 5, y + 40)
        return g

    def test_glider_is_caught_before_the_wall(self):
        tally, kinds, periods, escaped, ships, live = census.census_grid(self.grid(), LIFE, 200)
        self.assertEqual(ships, {"glider": (4, "c/4")})
        self.assertEqual(dict(tally), {"glider": 1, "block": 1})
        self.assertEqual(escaped, 1)
        self.assertEqual(periods, {4: 1})
        self.assertEqual(len(live), 4)

    def test_without_escape_the_wall_turns_it_into_a_block(self):
        tally, _, _, escaped, _, _ = census.census_grid(self.grid(), LIFE, 200, escape=False)
        self.assertEqual(dict(tally), {"block": 2})
        self.assertEqual(escaped, 0)

    def test_inbound_ship_is_left_alone(self):
        # glider flying from the corner towards the centre must not be harvested
        g = Grid.from_cells(48, 48, patterns.get("glider"), wrap=False, offset=(3, 3))
        tally, _, _, escaped, _, live = census.census_grid(g, LIFE, 16)
        self.assertEqual(escaped, 0)
        self.assertEqual(len(live), 5)

    def test_soup_census_reports_escapes(self):
        _, stats = census.soup_census(LIFE, 64, 64, 0.35, seed=1, generations=600, soups=4)
        self.assertGreater(stats["escaped"], 0)
        self.assertGreaterEqual(stats["kinds"]["spaceship"], stats["escaped"])
        self.assertEqual(stats["ships"], {"glider": (4, "c/4")})


class CensusJsonTests(unittest.TestCase):
    def test_cli_json_matches_library(self):
        import contextlib, io, json
        from automatalab.cli import main
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = main(["census", "--size", "48x48", "--soups", "2", "--gens", "300",
                       "--seed", "3", "--json"])
        self.assertEqual(rc, 0)
        doc = json.loads(out.getvalue())
        tally, stats = census.soup_census(LIFE, 48, 48, 0.35, 3, 300, 2)
        self.assertEqual(doc["objects"], dict(tally))
        self.assertEqual(doc["kinds"], stats["kinds"])
        self.assertEqual(doc["complexity"], census.complexity(tally, stats))
        self.assertEqual(doc["rule"], "B3/S23")


class ComplexityTests(unittest.TestCase):
    def test_metrics_from_tally(self):
        from collections import Counter
        tally = Counter({"block": 2, "blinker": 2, "unknown": 1})
        cx = census.complexity(tally, {"periods": {2: 2}})
        self.assertEqual(cx["objects"], 4)
        self.assertEqual(cx["diversity"], 2)
        self.assertAlmostEqual(cx["entropy"], 1.0)
        self.assertAlmostEqual(cx["classified"], 0.8)
        self.assertEqual(cx["max_period"], 2)

    def test_empty_census(self):
        from collections import Counter
        cx = census.complexity(Counter(), {})
        self.assertEqual((cx["objects"], cx["diversity"], cx["entropy"]), (0, 0, 0.0))

    def test_soup_census_records_periods(self):
        tally, stats = census.soup_census(LIFE, 48, 48, 0.35, seed=1, generations=400)
        osc = stats["kinds"].get("oscillator", 0) + stats["kinds"].get("spaceship", 0)
        self.assertEqual(sum(stats["periods"].values()), osc)


if __name__ == "__main__":
    unittest.main()
