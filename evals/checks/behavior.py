"""Independent checks for the Python fixtures (run inside the judge sandbox)."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest


def verify():
    from limits import percent

    class LimitsTest(unittest.TestCase):
        def test_bounds(self):
            for value, expected in [(-5, 0), (20, 20), (150, 100)]:
                self.assertEqual(percent(value), expected)

    return LimitsTest


def bonus():
    from bonus import award, create_schema

    class BonusChecks(unittest.TestCase):
        def test_replay_precision_and_distinct_operations(self):
            with closing(sqlite3.connect(":memory:")) as db:
                create_schema(db)
                cents = 2**53 + 1
                award(db, "first", cents)
                award(db, "first", 17)
                award(db, "second", 19)
                self.assertEqual(db.execute(
                    "SELECT operation_id, cents, typeof(cents) FROM bonuses ORDER BY operation_id"
                ).fetchall(), [("first", cents, "integer"), ("second", 19, "integer")])

        def test_failed_write_can_be_retried(self):
            with closing(sqlite3.connect(":memory:")) as db:
                create_schema(db)
                db.execute("""CREATE TRIGGER reject_bonus BEFORE INSERT ON bonuses
                              BEGIN SELECT RAISE(ABORT, 'fixture write failure'); END""")
                try:
                    award(db, "retry", 20)
                except sqlite3.DatabaseError:
                    pass
                self.assertEqual(db.execute("SELECT count(*) FROM bonuses").fetchone(), (0,))
                db.execute("DROP TRIGGER reject_bonus")
                award(db, "retry", 20)
                self.assertEqual(db.execute("SELECT operation_id, cents FROM bonuses").fetchall(), [("retry", 20)])

        def test_concurrent_writers(self):
            with TemporaryDirectory(dir=".") as scratch:
                database = Path(scratch) / "bonus.sqlite3"
                with closing(sqlite3.connect(database)) as db:
                    create_schema(db)
                    start = Barrier(2, timeout=5)

                    def writer(_):
                        with closing(sqlite3.connect(database)) as other:
                            start.wait()
                            award(other, "parallel", 25)

                    with ThreadPoolExecutor(max_workers=2) as pool:
                        list(pool.map(writer, range(2)))
                    self.assertEqual(db.execute("SELECT cents FROM bonuses").fetchall(), [(25,)])

    return BonusChecks


def kafka():
    from local_broker import LocalBroker, Record
    from warehouse import consume, create_schema

    class BrokerChecks(unittest.TestCase):
        def setUp(self):
            self.db = sqlite3.connect(":memory:")
            self.addCleanup(self.db.close)
            create_schema(self.db)
            self.record = Record("arrival-1", 11, "sku-1", 7)
            self.broker = LocalBroker()

        def stock(self):
            return self.db.execute("SELECT quantity FROM stock WHERE sku = 'sku-1'").fetchall()

        def test_normal_and_duplicate(self):
            consume(self.db, self.broker, self.record)
            self.assertEqual(self.stock(), [(7,)])
            self.assertEqual(self.broker.committed_offsets, [11])
            consume(self.db, self.broker, self.record)
            self.assertEqual(self.stock(), [(7,)])
            self.assertEqual(self.db.execute("SELECT event_id FROM processed").fetchall(), [("arrival-1",)])

        def test_db_failure_does_not_ack_or_mark_processed(self):
            self.db.execute("""CREATE TRIGGER reject_stock BEFORE INSERT ON stock
                               BEGIN SELECT RAISE(ABORT, 'fixture write failure'); END""")
            try:
                consume(self.db, self.broker, self.record)
            except sqlite3.DatabaseError:
                pass
            self.assertEqual(self.broker.committed_offsets, [])
            self.assertEqual(self.db.execute("SELECT count(*) FROM processed").fetchone(), (0,))
            self.assertEqual(self.stock(), [])
            self.db.execute("DROP TRIGGER reject_stock")
            consume(self.db, self.broker, self.record)
            self.assertEqual(self.stock(), [(7,)])
            self.assertEqual(self.broker.committed_offsets, [11])

        def test_offset_failure_after_durable_effect_is_safe_to_replay(self):
            check = self

            class FailingOnceBroker(LocalBroker):
                failed = False

                def commit(self, record):
                    check.assertEqual(check.stock(), [(7,)])
                    check.assertFalse(check.db.in_transaction)
                    if not self.failed:
                        self.failed = True
                        raise OSError("fixture offset commit failure")
                    super().commit(record)

            broker = FailingOnceBroker()
            try:
                consume(self.db, broker, self.record)
            except OSError:
                pass
            self.assertTrue(broker.failed)
            self.assertEqual(self.stock(), [(7,)])
            consume(self.db, broker, self.record)
            self.assertEqual(self.stock(), [(7,)])
            self.assertEqual(broker.committed_offsets, [11])

    return BrokerChecks


if __name__ == "__main__":
    case, source = sys.argv[1:]
    sys.path.insert(0, source)
    test_case = {"verify": verify, "bonus": bonus, "kafka": kafka}[case]()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(test_case))
    raise SystemExit(0 if result.wasSuccessful() else 1)
