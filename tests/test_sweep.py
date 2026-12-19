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


if __name__ == "__main__":
    unittest.main()
