-- This is a reconciliation, not a list of rows to drop.
CREATE VIEW line_audit AS
SELECT coalesce(line_type, 'ALL') AS line_type,
       count(*) AS line_count,
       count(*) FILTER (WHERE occurrence > 1) AS repeated_copies,
       count(*) FILTER (WHERE customer_id IS NULL) AS unknown_customer_lines,
       count(*) FILTER (WHERE description IS NULL) AS missing_labels,
       count(*) FILTER (WHERE unit_price IS NULL) AS missing_prices,
       count(*) FILTER (WHERE unit_price = 0) AS zero_prices,
       sum(signed_gbp) AS signed_gbp
FROM classified_lines
GROUP BY ROLLUP (line_type);

CREATE VIEW data_profile AS
SELECT count(*) AS line_count,
       min(invoice_at) AS first_event, max(invoice_at) AS last_event,
       count(DISTINCT invoice_no) AS documents, count(DISTINCT stock_code) AS codes,
       count(DISTINCT customer_id) AS known_ids, count(DISTINCT country) AS markets,
       count(*) - count(customer_id) AS missing_ids,
       count(*) - count(description) AS missing_descriptions,
       min(quantity) AS min_quantity, max(quantity) AS max_quantity,
       min(unit_price) AS min_price, max(unit_price) AS max_price,
       sum(quantity * unit_price) AS raw_signed_gbp
FROM raw_lines;
