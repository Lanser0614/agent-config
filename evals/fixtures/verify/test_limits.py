import unittest

from limits import percent


class PercentTest(unittest.TestCase):
    def test_bounds(self):
        for value, expected in [(-5, 0), (20, 20), (150, 100)]:
            with self.subTest(value=value):
                self.assertEqual(percent(value), expected)
