"""Acceptance checks for the reference UCI snapshot. Failure stops publication."""
from decimal import Decimal


def verify_model(db):
    def expect(label, query, expected):
        actual = db.execute(query).fetchone()
        if actual != expected:
            raise ValueError(f'{label}: expected {expected}, found {actual}')

    expect('Snapshot', """
        SELECT count(*), min(source_row), max(source_row), count(DISTINCT invoice_no),
               min(invoice_date)::VARCHAR, max(invoice_date)::VARCHAR,
               count(*) - count(country), count(*) - count(invoice_no)
        FROM classified_lines
    """, (541909, 2, 541910, 25900, '2010-12-01', '2011-12-09', 0, 0))

    expect('One document cannot span two countries or dates', """
        SELECT count(*) FROM (
            SELECT invoice_no FROM raw_lines GROUP BY invoice_no
            HAVING count(DISTINCT country) > 1 OR count(DISTINCT invoice_at::DATE) > 1
        )
    """, (0,))

    expect('Dimension joins preserve every merchandise line once', """
        WITH joined AS (
            SELECT source_row FROM fact_merchandise
            JOIN dim_date USING (invoice_date)
            JOIN dim_country USING (country)
            JOIN dim_product USING (stock_code)
        )
        SELECT count(*) - count(DISTINCT source_row),
               count(*) - (SELECT count(*) FROM fact_merchandise)
        FROM joined
    """, (0, 0))

    expect('Reconcile raw rows and signed amounts including exceptions', """
        WITH other AS (
            SELECT count(*) AS n, sum(signed_gbp) AS amount
            FROM classified_lines WHERE line_type NOT IN ('sale', 'cancellation')
        )
        SELECT p.line_count - o.n - i.n,
               p.raw_signed_gbp - o.amount - i.amount
        FROM data_profile p, other o, (
            SELECT sum(merchandise_lines) AS n, sum(gross_gbp) - sum(cancelled_gbp) AS amount
            FROM invoices
        ) i
    """, (0, 0))

    expect('Direct line aggregation agrees with invoice rollup', """
        WITH direct AS (
            SELECT date_trunc('month', invoice_date) AS mon,
                   count(DISTINCT invoice_no) FILTER (WHERE line_type = 'sale') AS orders,
                   sum(units) AS units, sum(signed_gbp) AS net
            FROM fact_merchandise
            WHERE invoice_date >= DATE '2011-10-01' AND invoice_date < DATE '2011-12-01'
            GROUP BY 1
        )
        SELECT count(*) FROM direct d JOIN monthly m
          ON m.month_start = d.mon AND d.orders = m.orders
          AND d.units = m.units AND d.net = m.net_gbp
        WHERE period_view = 'calendar' AND m.market = 'All markets'
    """, (2,))

    expect('Every bridge with two active months ties to the penny', """
        SELECT count(*) FROM bridge
        WHERE oct_orders > 0 AND nov_orders > 0 AND (
            order_effect_gbp IS NULL OR basket_effect_gbp IS NULL OR
            abs(order_effect_gbp + basket_effect_gbp + credit_effect_gbp - change_gbp) >= 0.005)
    """, (0,))

    expect('Country changes reconcile in both windows', """
        SELECT count(*) FROM (
            SELECT period_view FROM bridge GROUP BY 1
            HAVING sum(change_gbp) FILTER (WHERE market <> 'All markets')
                 = max(change_gbp) FILTER (WHERE market = 'All markets')
        )
    """, (2,))

    expect('Product changes reconcile to retailer', """
        SELECT sum(change_gbp) - (SELECT change_gbp FROM bridge
                    WHERE period_view = 'calendar' AND market = 'All markets')
        FROM product_changes
    """, (0,))

    # Reference values calculated by hand in Excel, independent of this pipeline.
    for month, orders, units, gross, credits, net in [
        (10, 3, 857, '1274.76', '34.65', '1240.11'),
        (11, 2, 1537, '2699.57', '0', '2699.57'),
    ]:
        expect(f'Denmark month {month}', f"""
            SELECT orders, units, gross_gbp, cancelled_gbp, net_gbp FROM monthly
            WHERE period_view = 'calendar' AND market = 'Denmark'
              AND month(month_start) = {month}
        """, (orders, units, Decimal(gross), Decimal(credits), Decimal(net)))

    expect('Denmark bridge', """
        SELECT round(order_effect_gbp, 2), round(basket_effect_gbp, 2),
               credit_effect_gbp, change_gbp FROM bridge
        WHERE market = 'Denmark' AND period_view = 'calendar'
    """, (-424.92, 1849.73, Decimal('34.65'), Decimal('1459.46')))
