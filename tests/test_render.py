import contextlib
import io
import json
import os
import re
import tempfile
import unittest

from automatalab import Grid, LIFE, WIREWORLD, parse_rule, run
from automatalab import patterns, render
from automatalab.cli import main


def _cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = main(argv)
    return rc, out.getvalue(), err.getvalue()


class PatternFileTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def rle(self, name, text):
        path = os.path.join(self.tmp.name, name)
        with open(path, "w") as fh:
            fh.write(text)
        return path

    def test_classify_reads_rle_file_and_its_rule(self):
        path = self.rle("ship.rle", "x = 5, y = 4, rule = B36/S23\nbo2bo$o4b$o3bo$4o!")
        rc, out, _ = _cli(["classify", path])
        self.assertEqual(rc, 0)
        self.assertIn("under B36/S23", out)
        self.assertIn("c/2 spaceship", out)

    def test_explicit_rule_overrides_rle_rule(self):
        path = self.rle("ship.rle", "x = 5, y = 4, rule = B36/S23\nbo2bo$o4b$o3bo$4o!")
        rc, out, _ = _cli(["classify", path, "--rule", "life"])
        self.assertIn("under B3/S23: lwss", out)

    def test_run_uses_rle_rule(self):
        path = self.rle("rep.rle", "x = 5, y = 5, rule = B36/S23\n2b3o$bo2bo$o3bo$o2bo$3o!")
        rc, out, _ = _cli(["run", "--pattern", path, "--size", "64x64", "--gens", "12"])
        self.assertEqual(rc, 0)
        self.assertIn("rule B36/S23", out)
        self.assertIn("final 24", out)

    def test_run_saves_final_generation_as_rle(self):
        out = os.path.join(self.tmp.name, "final.rle")
        rc, stdout, _ = _cli(["run", "--size", "40x30", "--gens", "37", "--seed", "5",
                              "--rule", "B36/S23", "--save-rle", out])
        self.assertEqual(rc, 0)
        with open(out) as fh:
            cells, rule = patterns.parse_rle(fh.read())
        self.assertEqual(rule, "B36/S23")
        final = run(Grid.random(40, 30, 0.3, seed=5), parse_rule("B36/S23"), 37)[-1]
        self.assertEqual(len(cells), final.population())
        self.assertIn("generation 37, %d cells" % final.population(), stdout)

    def test_pattern_larger_than_grid_is_an_error(self):
        rc, _, err = _cli(["run", "--pattern", "gosper-gun", "--size", "16x16", "--gens", "1"])
        self.assertEqual(rc, 2)
        self.assertIn("36x9 but the grid is only 16x16", err)

    def test_missing_and_empty_files(self):
        rc, _, err = _cli(["classify", os.path.join(self.tmp.name, "nope.rle")])
        self.assertEqual(rc, 2)
        self.assertIn("error:", err)
        rc, _, err = _cli(["classify", self.rle("empty.rle", "x = 0, y = 0\n!")])
        self.assertEqual(rc, 2)
        self.assertIn("no live cells", err)


class CommandOutputTests(unittest.TestCase):
    def test_rules_lists_every_registered_rule_once(self):
        rc, out, _ = _cli(["rules"])
        self.assertEqual(rc, 0)
        for text in ("Life           B3/S23         2 states  lambda 0.273",
                     "Wireworld      Wireworld      4 states",
                     "Brian's Brain  B2/S/C3        3 states"):
            self.assertIn(text, out)
        self.assertEqual(out.count("B3/S23 "), 1)
        self.assertIn("gosper-gun", out)

    def test_classify_reports_period_and_displacement(self):
        rc, out, _ = _cli(["classify", "lwss"])
        self.assertEqual(out.strip(), "lwss under B3/S23: lwss (kind=spaceship, period=4, "
                                      "displacement=(-2, 0), settled after 0 gens)")

    def test_census_table_totals_match_kinds(self):
        rc, out, _ = _cli(["census", "--size", "48x48", "--soups", "2", "--gens", "300"])
        lines = out.splitlines()
        kinds = dict(kv.split("=") for kv in lines[2][len("by kind: "):].split(", "))
        rows = [int(line.split()[-1]) for line in lines[4:]]
        self.assertEqual(sum(rows), sum(int(v) for v in kinds.values()))


class EncodingTests(unittest.TestCase):
    def test_two_state_round_trip(self):
        frames = run(Grid.random(37, 23, 0.4, seed=3), LIFE, 25)
        enc = render.encode_frames(frames, 2)
        dec = render.decode_frames(enc, 37 * 23, 2)
        self.assertEqual([bytes(d) for d in dec], [bytes(f.cells) for f in frames])

    def test_multi_state_round_trip(self):
        g = Grid(96, 64, wrap=False)
        for (x, y), s in patterns.wireworld_clocks().items():
            g.set(x, y, s)
        frames = run(g, WIREWORLD, 20)
        enc = render.encode_frames(frames, 4)
        dec = render.decode_frames(enc, 96 * 64, 4)
        self.assertEqual([bytes(d) for d in dec], [bytes(f.cells) for f in frames])

    def test_many_state_round_trip(self):
        rule = parse_rule("B34/S1/C25")
        frames = run(Grid.random(30, 20, 0.4, seed=8), rule, 40)
        self.assertGreater(max(max(f.cells) for f in frames), 9)
        enc = render.encode_frames(frames, rule.states)
        dec = render.decode_frames(enc, 600, rule.states)
        self.assertEqual([bytes(d) for d in dec], [bytes(f.cells) for f in frames])

    def test_large_gaps(self):
        g = Grid(200, 200)
        g.set(199, 199, 1)
        g.set(0, 0, 1)
        enc = render.encode_frames([g], 2)
        self.assertEqual(bytes(render.decode_frames(enc, 40000)[0]), bytes(g.cells))

    def test_still_life_frames_are_empty_deltas(self):
        g = Grid.from_cells(10, 10, patterns.get("block"), offset=(3, 3))
        enc = render.encode_frames(run(g, LIFE, 3), 2)
        self.assertEqual(enc[1:], ["", "", ""])


class ViewerTests(unittest.TestCase):
    def test_viewer_embeds_json(self):
        frames = run(Grid.from_cells(12, 12, patterns.get("glider")), LIFE, 8)
        html = render.build_viewer([{"rule": LIFE, "frames": frames, "title": "g"}], "t")
        self.assertTrue(html.startswith("<!DOCTYPE html>"))
        m = re.search(r"const DATA = (\{.*?\});\n", html, re.S)
        data = json.loads(m.group(1))
        sim = data["sims"][0]
        self.assertEqual(sim["rule"], "B3/S23")
        self.assertEqual(len(sim["frames"]), 9)
        self.assertEqual(sim["population"], [5] * 9)

    def test_viewer_has_zoom_levels(self):
        html = render.build_viewer([{"rule": LIFE, "frames": [Grid(8, 8)]}])
        for z in ("0", "1", "2", "4", "8", "16"):
            self.assertIn('<option value="%s">' % z, html)
        self.assertIn("function applyZoom()", html)
        self.assertIn('id="png"', html)

    def test_cli_run_writes_viewer(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "v.html")
            with contextlib.redirect_stdout(io.StringIO()):
                rc = main(["run", "--rule", "B36/S23", "--size", "32x32", "--gens", "20",
                           "--seed", "2", "--out", out])
            self.assertEqual(rc, 0)
            self.assertGreater(os.path.getsize(out), 1000)

    def test_cli_classify_rejects_wireworld_cleanly(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            rc = main(["classify", "blinker", "--rule", "wireworld"])
        self.assertEqual(rc, 2)
        self.assertIn("two-state", err.getvalue())

    def test_cli_run_rejects_pattern_with_wireworld(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            rc = main(["run", "--rule", "wireworld", "--pattern", "glider", "--gens", "1"])
        self.assertEqual(rc, 2)
        self.assertIn("--pattern", err.getvalue())

    def test_cli_rejects_out_of_range_numbers(self):
        bad = [["run", "--density", "1.5"], ["run", "--density", "x"],
               ["run", "--gens", "-3"], ["run", "--cycle-check", "0"],
               ["census", "--soups", "0"], ["census", "--density", "-0.1"],
               ["classify", "blinker", "--gens", "0"]]
        for argv in bad:
            err = io.StringIO()
            with self.assertRaises(SystemExit, msg=argv) as cm, contextlib.redirect_stderr(err):
                main(argv)
            self.assertEqual(cm.exception.code, 2)
            self.assertIn("error: argument", err.getvalue(), argv)

    def test_cli_rejects_bad_rule(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            main(["run", "--rule", "B9/S", "--gens", "1"])


if __name__ == "__main__":
    unittest.main()
