-- Grain: one Excel line. Never fill a price from another transaction.
-- The prefix belongs to the invoice. Stock codes such as 35004C have a different meaning.
CREATE TABLE classified_lines AS
WITH tagged AS (
    SELECT *,
        invoice_at::DATE AS invoice_date,
        upper(trim(stock_code)) AS code,
        starts_with(upper(invoice_no), 'C') AS is_credit,
        quantity * unit_price AS signed_gbp,
        row_number() OVER (
            PARTITION BY invoice_no, stock_code, description, quantity, invoice_at,
                         unit_price, customer_id, country
            ORDER BY source_row
        ) AS occurrence
    FROM raw_lines
)
SELECT * EXCLUDE (code, is_credit),
    CASE
        WHEN code IN ('POST', 'C2', 'DOT', '23444') THEN 'shipping'
        WHEN code = '23574' THEN 'packing'
        WHEN code = 'D' THEN 'discount'
        WHEN code IN ('M', 'B') THEN 'adjustment'
        WHEN code IN ('AMAZONFEE', 'BANK CHARGES', 'CRUK') THEN 'fee'
        WHEN code = 'S' THEN 'sample'
        WHEN starts_with(code, 'GIFT_') OR description ILIKE '%gift voucher%' THEN 'voucher'
        WHEN unit_price IS NULL THEN 'unpriced'
        WHEN unit_price = 0 THEN 'zero_price'
        WHEN invoice_no IS NULL OR code IS NULL OR unit_price < 0 THEN 'review'
        WHEN NOT is_credit AND quantity > 0 THEN 'sale'
        WHEN is_credit AND quantity < 0 THEN 'cancellation'
        ELSE 'review'
    END AS line_type
FROM tagged;

-- These dimensions keep one row per key. An item's historical description remains in raw_lines.
CREATE TABLE dim_product AS
SELECT upper(trim(stock_code)) AS stock_code,
       mode(trim(description) ORDER BY trim(description)) AS product_name
FROM classified_lines
WHERE line_type IN ('sale', 'cancellation')
GROUP BY 1;

CREATE TABLE dim_date AS
SELECT day::DATE AS invoice_date, date_trunc('month', day)::DATE AS month_start,
       last_day(day) AS month_end
FROM generate_series((SELECT min(invoice_date) FROM classified_lines),
                     (SELECT max(invoice_date) FROM classified_lines),
                     INTERVAL '1 day') AS calendar(day);

CREATE TABLE dim_country AS
SELECT DISTINCT country FROM raw_lines;

CREATE TABLE fact_merchandise AS
SELECT source_row, invoice_no, invoice_date, country,
       upper(trim(stock_code)) AS stock_code, customer_id,
       quantity, unit_price, signed_gbp, line_type, occurrence,
       CASE WHEN line_type = 'sale' THEN quantity ELSE 0 END AS units,
       CASE WHEN line_type = 'sale' THEN signed_gbp ELSE 0 END AS gross_gbp,
       CASE WHEN line_type = 'cancellation' THEN -signed_gbp ELSE 0 END AS cancelled_gbp
FROM classified_lines
WHERE line_type IN ('sale', 'cancellation');

-- A sale contributes one order regardless of its line count. Credits have separate IDs.
CREATE TABLE invoices AS
SELECT invoice_no, country, invoice_date,
       count(*) AS merchandise_lines,
       sum(units) AS units, sum(gross_gbp) AS gross_gbp,
       sum(cancelled_gbp) AS cancelled_gbp, sum(signed_gbp) AS net_gbp,
       sum(CASE WHEN customer_id IS NULL THEN signed_gbp ELSE 0 END) AS unknown_customer_net_gbp
FROM fact_merchandise
GROUP BY invoice_no, country, invoice_date;
