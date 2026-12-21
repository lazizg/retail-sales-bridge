-- Book orders at October's AOV first. Apply the basket change to November's orders.
-- This puts the interaction between volume and basket in the basket component.
CREATE VIEW bridge AS
WITH months AS (
    SELECT period_view, market,
           coalesce(o.orders, 0) AS oct_orders, coalesce(n.orders, 0) AS nov_orders,
           coalesce(o.net_gbp, 0) AS oct_net_gbp, coalesce(n.net_gbp, 0) AS nov_net_gbp,
           o.aov_gbp AS oct_aov, n.aov_gbp AS nov_aov,
           coalesce(o.cancelled_gbp, 0) - coalesce(n.cancelled_gbp, 0) AS credit_effect_gbp
    FROM (SELECT * FROM monthly WHERE month_start = DATE '2011-10-01') o
    FULL OUTER JOIN (SELECT * FROM monthly WHERE month_start = DATE '2011-11-01') n
    USING (period_view, market)
)
SELECT period_view, market, oct_orders, nov_orders, oct_net_gbp, nov_net_gbp,
       nov_net_gbp - oct_net_gbp AS change_gbp,
       CASE WHEN oct_orders > 0 AND nov_orders > 0
            THEN (nov_orders - oct_orders) * oct_aov END AS order_effect_gbp,
       (nov_aov - oct_aov) * nov_orders AS basket_effect_gbp,
       credit_effect_gbp
FROM months;

-- Keep the original as the headline. Change one assumption at a time.
CREATE VIEW sensitivity AS
WITH versions AS (
    SELECT 'All calendar days' AS scenario, month_start, net_gbp
    FROM monthly WHERE market = 'All markets' AND period_view = 'calendar'
    UNION ALL
    SELECT 'Last 28 days', month_start, net_gbp
    FROM monthly WHERE market = 'All markets' AND period_view = 'last_28_days'
    UNION ALL
    SELECT 'Omit largest sale each month', month_start,
           sum(CASE WHEN size_rank = 1 AND gross_gbp > 0 THEN 0 ELSE net_gbp END)
    FROM comparison_invoices
    WHERE period_view = 'calendar'
    GROUP BY month_start
    UNION ALL
    SELECT 'One copy per exact line', date_trunc('month', invoice_date)::DATE, sum(signed_gbp)
    FROM fact_merchandise
    WHERE occurrence = 1 AND invoice_date >= DATE '2011-10-01' AND invoice_date < DATE '2011-12-01'
    GROUP BY 2
), pairs AS (
    SELECT scenario,
           max(net_gbp) FILTER (WHERE month_start = DATE '2011-10-01') AS oct_gbp,
           max(net_gbp) FILTER (WHERE month_start = DATE '2011-11-01') AS nov_gbp
    FROM versions GROUP BY scenario
)
SELECT *, nov_gbp - oct_gbp AS change_gbp,
       round(100 * (nov_gbp - oct_gbp) / nullif(oct_gbp, 0), 2) AS change_pct
FROM pairs;
