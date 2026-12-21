-- Two views of the same facts. Filter period_view before aggregating.
CREATE VIEW comparison_invoices AS
SELECT p.period_view, d.month_start, i.*,
       row_number() OVER (
           PARTITION BY p.period_view, d.month_start
           ORDER BY i.gross_gbp DESC, i.invoice_no
       ) AS size_rank
FROM invoices i
JOIN dim_date d USING (invoice_date)
CROSS JOIN (VALUES ('calendar'), ('last_28_days')) p(period_view)
WHERE d.month_start IN (DATE '2011-10-01', DATE '2011-11-01')
  AND (p.period_view = 'calendar' OR d.invoice_date >= d.month_end - 27);

-- Grouping sets calculate the retailer total and each market at the same time.
-- Never add the 'All markets' row to the individual countries.
CREATE TABLE monthly AS
WITH totals AS (
    SELECT period_view, month_start, coalesce(country, 'All markets') AS market,
           count(*) FILTER (WHERE gross_gbp > 0) AS orders,
           sum(units) AS units, sum(gross_gbp) AS gross_gbp,
           sum(cancelled_gbp) AS cancelled_gbp, sum(net_gbp) AS net_gbp,
           sum(unknown_customer_net_gbp) AS unknown_customer_net_gbp
    FROM comparison_invoices
    GROUP BY GROUPING SETS ((period_view, month_start), (period_view, month_start, country))
)
SELECT *,
       gross_gbp / nullif(orders, 0) AS aov_gbp,
       gross_gbp / nullif(units, 0) AS asp_gbp,
       units / nullif(orders, 0) AS upt
FROM totals;

-- Selecting a SKU changes the grain. Net contributions add up across SKUs.
CREATE VIEW product_changes AS
WITH sku AS (
    SELECT stock_code,
           sum(CASE WHEN invoice_date < DATE '2011-11-01' THEN signed_gbp ELSE 0 END) AS oct_gbp,
           sum(CASE WHEN invoice_date >= DATE '2011-11-01' THEN signed_gbp ELSE 0 END) AS nov_gbp
    FROM fact_merchandise
    WHERE invoice_date >= DATE '2011-10-01' AND invoice_date < DATE '2011-12-01'
    GROUP BY stock_code
)
SELECT s.*, p.product_name, nov_gbp - oct_gbp AS change_gbp
FROM sku s JOIN dim_product p USING (stock_code);
