import sqlite3
import unittest

from scripts.compute_metrics import variable_sum


HEAT = "ITE Liquid Cooled Heat Extraction Energy"


class LiquidHeatTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript("""
            CREATE TABLE ReportDataDictionary (
                ReportDataDictionaryIndex INTEGER PRIMARY KEY, KeyValue TEXT,
                Name TEXT, ReportingFrequency TEXT, ScheduleName TEXT
            );
            CREATE TABLE ReportData (ReportDataDictionaryIndex INTEGER, TimeIndex INTEGER, Value REAL);
            CREATE TABLE Time (TimeIndex INTEGER, EnvironmentPeriodIndex INTEGER, WarmupFlag INTEGER);
            CREATE TABLE EnvironmentPeriods (EnvironmentPeriodIndex INTEGER, EnvironmentType INTEGER);
            INSERT INTO EnvironmentPeriods VALUES (1, 1), (2, 3);
            INSERT INTO Time VALUES (1, 1, 0), (2, 2, 1), (3, 2, 0), (4, 2, NULL);
        """)

    def add_series(self, key, values, frequency="Hourly", schedule=None):
        index = self.db.execute(
            "INSERT INTO ReportDataDictionary VALUES (NULL, ?, ?, ?, ?)",
            (key, HEAT, frequency, schedule)).lastrowid
        self.db.executemany("INSERT INTO ReportData VALUES (?, ?, ?)",
                            [(index, time, value) for time, value in values])

    def test_counts_each_equipment_key_once(self):
        self.add_series("A", [(3, 10), (4, 20)])
        self.add_series("A", [(4, 30)], "Daily")
        self.add_series("B", [(3, 15), (4, 25)])
        self.assertEqual(variable_sum(self.db, HEAT), 70)

    def test_prefers_unrestricted_output_for_each_key(self):
        self.add_series("A", [(4, 20)], schedule="Afternoon")
        self.add_series("A", [(4, 30)], "Daily")
        self.add_series("B", [(3, 40)])
        self.assertEqual(variable_sum(self.db, HEAT), 70)

    def test_excludes_design_days_and_warmup(self):
        self.add_series("A", [(1, 100), (2, 200), (3, 10), (4, 20)])
        self.assertEqual(variable_sum(self.db, HEAT), 30)

    def test_equal_totals_from_different_keys(self):
        self.add_series("A", [(4, 30)], "Daily")
        self.add_series("B", [(4, 30)], "Daily")
        self.assertEqual(variable_sum(self.db, HEAT), 60)

    def test_distinguishes_missing_and_zero(self):
        self.assertIsNone(variable_sum(self.db, HEAT))
        self.add_series("A", [(3, None)])
        self.assertIsNone(variable_sum(self.db, HEAT))
        self.add_series("B", [(3, 0)])
        self.assertEqual(variable_sum(self.db, HEAT), 0)
