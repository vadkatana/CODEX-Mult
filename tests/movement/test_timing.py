"""Portable checks. Geometry and acting need the Blender audit and a human viewer."""

import unittest
from engine.movement.timing import Spring, ballistic, curve, impulse, rebound


class Timing(unittest.TestCase):
    def test_corner_and_follow_through(self):
        keys = [(1, 0), (12, 1), (18, 3), (34, 1.5)]
        for (start, a), (end, b) in zip(keys, keys[1:]):
            values = [curve(k / 10, keys) for k in range(start * 10, end * 10 + 1)]
            self.assertEqual(values, sorted(values, reverse=b < a))
            self.assertEqual((values[0], values[-1]), (a, b))
        self.assertGreater(curve(12.001, keys) - 1, 0.00001)
        self.assertLess(3 - curve(18.001, keys), 0.00001)

    def test_flight(self):
        z = [ballistic(i / 30, 20 / 30, 1.1, 0.2, 9.81) for i in range(21)]
        self.assertAlmostEqual(z[0], 1.1)
        self.assertAlmostEqual(z[-1], 0.2)
        for a, b, c in zip(z, z[1:], z[2:]):
            self.assertAlmostEqual((c - 2 * b + a) * 900, -9.81)
        self.assertEqual(impulse(-0.01, 3, 5), 0)
        self.assertAlmostEqual(impulse(10, 3, 5), 0.6)
        self.assertEqual(rebound(-1), 0)

    def test_lag(self):
        spring = Spring()
        first = spring.tick(1, 30)
        self.assertTrue(0 < first < 1)
        for _ in range(90):
            spring.tick(1, 30)
        self.assertAlmostEqual(spring.x, 1)
