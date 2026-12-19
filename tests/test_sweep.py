import unittest

from automatalab import LIFE, SEEDS, DAY_AND_NIGHT, WIREWORLD, parse_rule
from automatalab import sweep


class LambdaTests(unittest.TestCase):
    def test_life(self):
        self.assertAlmostEqual(sweep.langton_lambda(LIFE), 140 / 512.0)

    def test_extremes(self):
        self.assertEqual(sweep.langton_lambda(parse_rule("B/S")), 0.0)
        everything = parse_rule("B12345678/S012345678")
        self.assertAlmostEqual(sweep.langton_lambda(everything), (255 + 256) / 512.0)

    def test_seeds_and_day_night(self):
        self.assertAlmostEqual(sweep.langton_lambda(SEEDS), 28 / 512.0)
        # Day & Night is self-complementary, so exactly half the table is alive
        self.assertAlmostEqual(sweep.langton_lambda(DAY_AND_NIGHT), 0.5)

    def test_rejects_wireworld(self):
        with self.assertRaises(TypeError):
            sweep.langton_lambda(WIREWORLD)


class SweepTests(unittest.TestCase):
    def test_random_rules_are_seeded_distinct_and_b0_free(self):
        a = sweep.random_rules(20, seed=3)
        self.assertEqual([r.notation for r in a], [r.notation for r in sweep.random_rules(20, seed=3)])
        self.assertEqual(len(set(r.notation for r in a)), 20)
        self.assertTrue(all(0 not in r.birth for r in a))
        lams = [sweep.langton_lambda(r) for r in a]
        self.assertLess(min(lams), 0.25)
        self.assertGreater(max(lams), 0.6)

    def test_run_sweep_rows_sorted_and_deduplicated(self):
        rules = [DAY_AND_NIGHT, LIFE, SEEDS, parse_rule("B2/S")]
        rows = sweep.run_sweep(rules, 32, 32, generations=150, soups=1)
        self.assertEqual([r["rule"] for r in rows], ["B2/S", "B3/S23", "B3678/S34678"])
        self.assertEqual(tuple(rows[0]), sweep.COLUMNS)
        life = rows[1]
        self.assertGreater(life["objects"], 0)
        self.assertGreater(life["classified"], 0.5)

    def test_cli_sweep_prints_table(self):
        import contextlib, io
        from automatalab.cli import main
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = main(["sweep", "--rules", "life,B36/S23", "--size", "32x32",
                       "--gens", "100", "--soups", "1"])
        self.assertEqual(rc, 0)
        lines = out.getvalue().splitlines()
        self.assertTrue(lines[0].startswith("sweep: 2 rule(s)"))
        self.assertTrue(lines[2].startswith("B3/S23"))
        self.assertTrue(lines[3].startswith("B36/S23"))


    def test_cli_sweep_writes_csv(self):
        import contextlib, csv, io, os, tempfile
        from automatalab.cli import main
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "sweep.csv")
            with contextlib.redirect_stdout(io.StringIO()):
                rc = main(["sweep", "--random", "3", "--size", "24x24", "--gens", "50",
                           "--soups", "1", "--csv", path])
            self.assertEqual(rc, 0)
            with open(path, newline="") as fh:
                table = list(csv.reader(fh))
        self.assertEqual(tuple(table[0]), sweep.COLUMNS)
        self.assertEqual(len(table), 4)
        lams = [float(row[1]) for row in table[1:]]
        self.assertEqual(lams, sorted(lams))


    def test_svg_has_two_dots_per_rule_and_parses(self):
        import xml.dom.minidom
        rows = [{"rule": "B3/S23", "lambda": 0.273, "objects": 9, "diversity": 4,
                 "entropy": 1.9, "classified": 1.0, "max_period": 2, "final_population": 50},
                {"rule": "B2/S", "lambda": 0.055, "objects": 0, "diversity": 0,
                 "entropy": 0.0, "classified": 0.0, "max_period": 0, "final_population": 900}]
        doc = xml.dom.minidom.parseString(sweep.sweep_svg(rows))
        circles = doc.getElementsByTagName("circle")
        self.assertEqual(len(circles), 4)
        tips = [c.getElementsByTagName("title")[0].firstChild.data for c in circles]
        self.assertTrue(tips[0].startswith("B3/S23  lambda 0.273"))


if __name__ == "__main__":
    unittest.main()
