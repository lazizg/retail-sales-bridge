"""Offline checks for the production SQL. No workbook or download required."""
import unittest
from pathlib import Path

import duckdb


SQL = Path(__file__).resolve().parents[1] / "sql"


def line(invoice, qty, price, sku="35004C", date="2011-10-10", customer="42", market="UK"):
    return invoice, sku, "Example", qty, date, price, customer, market


class SalesRules(unittest.TestCase):
    def build(self, rows):
        self.db = duckdb.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute("""
            CREATE TABLE raw_lines (
                source_row INTEGER PRIMARY KEY, invoice_no VARCHAR, stock_code VARCHAR,
                description VARCHAR, quantity INTEGER, invoice_at TIMESTAMP,
                unit_price DECIMAL(15,3), customer_id VARCHAR, country VARCHAR
            )
        """)
        self.db.executemany("INSERT INTO raw_lines VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                            [(i, *row) for i, row in enumerate(rows, start=2)])
        for script in sorted(SQL.glob("*.sql")):
            self.db.execute(script.read_text(encoding="utf-8"))

    def test_worked_bridge(self):
        november = "2011-11-10"
        rows = [line(str(i), 1, 50) for i in range(100)]
        rows += [line(str(i), 1, 48, date=november) for i in range(100, 210)]
        rows += [line("C1", -2, 100), line("C2", -3, 100, date=november)]
        self.build(rows)
        result = self.db.execute("""
            SELECT oct_net_gbp, nov_net_gbp, order_effect_gbp,
                   basket_effect_gbp, credit_effect_gbp, change_gbp
            FROM bridge WHERE period_view = 'calendar' AND market = 'All markets'
        """).fetchall()
        self.assertEqual(result, [(4800, 4980, 500, -220, -100, 180)])

    def test_repeated_sku_and_missing_customer(self):
        repeat = line("1", 2, 8, customer=None)
        self.build([repeat, repeat, line("1", 1, 5, sku="12345", customer=None),
                    line("1", 1, 12, sku="POST"), line("C2", -1, 12, sku="POST"),
                    line("C3", -1, 7, sku="D"), line("C4", -1, 2)])
        result = self.db.execute("""
            SELECT orders, units, gross_gbp, cancelled_gbp, net_gbp,
                   unknown_customer_net_gbp, aov_gbp, upt
            FROM monthly WHERE period_view = 'calendar' AND market = 'UK'
        """).fetchall()
        self.assertEqual(result, [(1, 5, 37, 2, 35, 37, 37, 5)])
        audit = self.db.execute("""
            SELECT line_count, repeated_copies, signed_gbp FROM line_audit WHERE line_type = 'ALL'
        """).fetchone()
        self.assertEqual(audit, (7, 1, 28))
        dedup = self.db.execute("""
            SELECT oct_gbp FROM sensitivity WHERE scenario = 'One copy per exact line'
        """).fetchone()
        self.assertEqual(dedup, (19,))

    def test_exceptions_remain_visible(self):
        self.build([line("1", 1, 0), line("2", 2, None), line("3", 1, -4),
                    line("4", -1, 5), line("C5", 1, 7), line("6", 1, 12, sku="23444"),
                    line("7", 2, 5, sku="23574"), line("C8", -1, 9, sku="D")])
        types = self.db.execute("SELECT line_type FROM classified_lines ORDER BY source_row")
        self.assertEqual([r[0] for r in types.fetchall()],
                         ["zero_price", "unpriced", "review", "review", "review",
                          "shipping", "packing", "discount"])
        self.assertEqual(self.db.execute("SELECT count(*) FROM fact_merchandise").fetchone(), (0,))

    def test_credit_only_market_has_no_basket(self):
        self.build([line("C1", -1, 9, market="NZ"), line("2", 1, 12, date="2011-11-05")])
        result = self.db.execute("""
            SELECT orders, net_gbp, aov_gbp, asp_gbp, upt
            FROM monthly WHERE market = 'NZ' AND period_view = 'calendar'
        """).fetchall()
        self.assertEqual(result, [(0, -9, None, None, None)])
        bridge = self.db.execute("""
            SELECT change_gbp, order_effect_gbp, basket_effect_gbp
            FROM bridge WHERE market = 'NZ' AND period_view = 'calendar'
        """).fetchall()
        self.assertEqual(bridge, [(9, None, None)])

    def test_sku_variants_and_zero_after_removing_only_sale(self):
        self.build([line("1", 2, 5, sku="85123A"), line("1", 1, 5, sku="85123a")])
        self.assertEqual(self.db.execute("SELECT stock_code, oct_gbp FROM product_changes").fetchall(),
                         [("85123A", 15)])
        self.assertEqual(self.db.execute("""
            SELECT oct_gbp FROM sensitivity WHERE scenario = 'Omit largest sale each month'
        """).fetchone(), (0,))

    def test_final_28_days_include_first_eligible_date(self):
        days = ["2011-10-03", "2011-10-04", "2011-11-02", "2011-11-03"]
        self.build([line(str(i), 1, i, date=day) for i, day in enumerate(days, start=1)])
        result = self.db.execute("""
            SELECT scenario, oct_gbp, nov_gbp FROM sensitivity
            WHERE scenario IN ('All calendar days', 'Last 28 days') ORDER BY scenario
        """).fetchall()
        self.assertEqual(result, [("All calendar days", 3, 7), ("Last 28 days", 2, 4)])
