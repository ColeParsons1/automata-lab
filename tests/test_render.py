import contextlib
import io
import json
import os
import re
import tempfile
import unittest

from automatalab import Grid, LIFE, WIREWORLD, run
from automatalab import patterns, render
from automatalab.cli import main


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
