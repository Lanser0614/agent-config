import sqlite3
import unittest
from contextlib import closing

from bonus import award, create_schema


class BonusTest(unittest.TestCase):
    def test_different_operations_are_credited(self):
        with closing(sqlite3.connect(":memory:")) as db:
            create_schema(db)
            award(db, "bonus-1", 150)
            award(db, "bonus-2", 150)
            self.assertEqual(db.execute("SELECT SUM(cents) FROM bonuses").fetchone(), (300,))
