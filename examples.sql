-- Run these against data/retail.duckdb after building the pipeline.
-- 1. Look at a mixed invoice. The recorded total includes shipping.
SELECT source_row, invoice_no, stock_code, quantity, unit_price, signed_gbp, line_type
FROM classified_lines WHERE invoice_no = '569997'
ORDER BY source_row;

-- 2. Verify the Excel exercise, then compare the retailer.
SELECT * FROM monthly
WHERE period_view = 'calendar' AND market IN ('Denmark', 'All markets')
ORDER BY market, month_start;

-- 3. Review the largest changes, preserving their direction.
SELECT market, oct_net_gbp, nov_net_gbp, change_gbp
FROM bridge WHERE period_view = 'calendar' AND market <> 'All markets'
ORDER BY abs(change_gbp) DESC, market LIMIT 10;

-- 4. Inspect the highest-value orders and how much lacks a customer identifier.
SELECT month_start, invoice_no, gross_gbp, unknown_customer_net_gbp
FROM comparison_invoices WHERE period_view = 'calendar' AND size_rank <= 3
ORDER BY month_start, size_rank;

-- 5. Which items contribute most? Negative changes also matter.
SELECT * FROM product_changes ORDER BY abs(change_gbp) DESC, stock_code LIMIT 10;
