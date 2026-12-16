import math
import unittest
from engine.movement.fracture import tessellate, scatter, dent
from engine.movement.rehearsal import boundaries, exposures


class BreakTests(unittest.TestCase):
    def test_cells_tile_the_panel(self):
        for seed in range(5):
            cells = list(tessellate(5.2, 6, 9, 7, seed))
            self.assertEqual(len(cells), 63)
            area = 0
            for site, poly in cells:
                s = sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(poly, poly[1:] + poly[:1])) / 2
                self.assertGreater(s, 0)
                area += s
            self.assertAlmostEqual(area, 5.2 * 6, places=7)

    def test_deterministic_layout(self):
        def layout(seed):
            return list(tessellate(3, 3, 7, 6, seed))

        self.assertEqual(layout(222), layout(222))
        self.assertNotEqual(layout(221), layout(222))

    def test_invalid_rate(self):
        with self.assertRaises(ValueError):
            list(scatter((1, 2, 3), (1, 0, 1), 20, 0.0, 20))
        with self.assertRaises(ValueError):
            list(tessellate(1, 1, 100, 100, 1))

    def test_ballistic_then_bounces_to_rest(self):
        path = list(scatter((0, 0, 2), (4, 1, 0), 10, 1 / 30, 150, floor=0.2))
        self.assertAlmostEqual(path[15][0][2], 0.75)
        self.assertTrue(all(p[2] >= 0.2 for p, _ in path))
        self.assertGreater(path[20][0][2], 0.2)
        self.assertTrue(path[-1][1])
        self.assertLess(math.dist(path[-2][0], path[-1][0]), 1e-6)

    def test_initial_contact(self):
        path = list(scatter((0, 0, 0), (0, 0, 0), 10, 1 / 30, 2))
        self.assertEqual(path[-1], ((0, 0, 0), True))

    def test_dent_is_local(self):
        for pt in [(0, 1, 0), (2, 0, 0), (0, 0, 3)]:
            self.assertEqual(dent(pt, (0, 0, 0), (2, 1, 3), 1), (0, 0, 0))
        self.assertAlmostEqual(dent((0, 0, 0), (0, 0, 0), (2, 1, 3), 1.2)[1], -1.2)

    def test_shot_windows_cannot_drop_or_duplicate_frames(self):
        cuts = [[1, 110], [111, 450], [451, 780]]
        self.assertEqual(boundaries(cuts, 780), cuts)
        for invalid in ([[0, 100]], [[1, 99]], [[1, 70], [70, 100]], [[1, 59], [61, 100]], [[1, 100.0]]):
            with self.assertRaises(ValueError):
                boundaries(invalid, 100)
        with self.assertRaises(ValueError):
            boundaries([[1, 1000]], 1000)

    def test_irregular_holds_preserve_all_incoming_cuts(self):
        cuts = [[1, 4], [5, 8], [9, 9]]
        self.assertEqual(exposures(cuts, [1, 5, 9, 2, 2], 9), [(1, 1), (2, 3), (5, 4), (9, 1)])
        for ids in ([1, 9], [1, 5], [1, 5, 9, 10], [True, 5, 9], [1, 5, 8.5, 9]):
            with self.assertRaises(ValueError):
                exposures(cuts, ids, 9)
