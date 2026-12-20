# What changed in retail sales?

**Project brief · Sales analytics**  
A trading manager has time to investigate one movement before the next review. Did the business book fewer orders, sell smaller baskets, or record more cancellations? Which market explains the largest part of the change?

The first comparison will cover **October and November 2011**. A second view will compare the last 28 calendar days of each month to check how much a different number of weekdays matters. December 2011 ends on the 9th in the source.

**Status** · Analysis design. The [implementation plan](https://github.com/lazizg/retail-sales-bridge/issues) tracks the first build. The worked example uses illustrative figures.

## The management view

| Question | Planned view | Decision |
| --- | --- | --- |
| How much did sales change? | A waterfall from October net sales to November net sales | Pick the largest driver in pounds |
| Where did it happen? | Country contributions ranked by absolute change, with signs and product detail | Select a market and inspect the underlying lines |
| Is the pattern broad? | Compare the full result with a view excluding the largest positive invoice in each month | Decide between an account review and a wider trading review |

## A small test before building the dashboard

Suppose the previous month had 100 orders averaging £50 and £200 in cancellations. This month has 110 orders averaging £48 and £300 in cancellations.

| Step | Change | Running value |
| --- | ---: | ---: |
| Previous net sales | | £4,800 |
| 10 extra orders at the old basket value | +£500 | £5,300 |
| £2 smaller baskets across 110 orders | −£220 | £5,080 |
| £100 more cancellations | −£100 | £4,980 |

The dashboard must explain the full **£180 increase**. This ordering assigns the interaction between order count and basket value to basket value. It is an accounting breakdown. A pricing or promotion hypothesis needs separate evidence.

## Measurement rules

- **One row is an invoice line.** Keep source row numbers. Profile repeated lines before removing anything. Count each invoice with eligible positive sales once, even if it contains many products.
- **Gross sales** sum positive quantities times positive unit prices on non-cancellation merchandise lines. **Average order value** divides gross sales by distinct qualifying invoices.
- **Cancellations** use the absolute value of negative merchandise lines with a C-prefixed invoice and a positive price. Recognize them on their recorded dates. **Net sales** subtract this amount from gross sales. No original-order link is assumed.
- **Exceptions** include ambiguous signs, non-merchandise fees, adjustments and missing prices. Reconcile their signed amounts and row counts to the source. Keep sales with unknown customer IDs in the sales total.
- **Aggregation** uses signed amounts for additive country and item contributions. Recompute distinct invoices and ratios under each filter. Under a product filter, label the ratio “selected product sales per qualifying invoice”. If either period has no orders, show the net change and mark the basket split unavailable.

## Build plan

1. **Profile** the workbook and classify lines. Tie the raw signed total to merchandise plus exceptions.
2. **Model** the sales fact, date, product and country tables in DuckDB. Produce a monthly bridge and an independent invoice-level check.
3. **Publish** a filtered BI view, a screenshot and a short trading note with one supported recommendation. Reconcile the unfiltered view and a market slice to SQL. Keep calculations at full precision until display.

**Planned tools** · Python for the workbook import, SQL for transformations and a BI front end. The first dashboard can run in a browser using Google Data Studio. The Power BI extension will use the same model to check relationships and DAX filter context.

**Source** · Daqing Chen, [Online Retail](https://archive.ics.uci.edu/dataset/352/online+retail), UCI Machine Learning Repository, [DOI](https://doi.org/10.24432/C5BW33), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Historical UK retail transactions in GBP. Costs and cash settlement are outside the source.
