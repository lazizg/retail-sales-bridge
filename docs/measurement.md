# How the workbook becomes a sales comparison

## Input

[Daqing Chen, Online Retail (2015)](https://doi.org/10.24432/C5BW33) contains transactions for a UK online retailer. The [source workbook](https://archive.ics.uci.edu/dataset/352/online+retail) spans 1 December 2010 through 9 December 2011. The database retains the original timestamps without assuming a timezone. Use October and November 2011 for the comparison because the final December is incomplete.

Each Excel row describes a line on a document. One document can contain multiple products, repeated items and fees. Retain the sheet row number for traceability.

| Raw fields | DuckDB representation | Reason |
| --- | --- | --- |
| InvoiceNo, StockCode, CustomerID | Text | Preserve codes, letters and blank customer IDs |
| Description, Country | Text | Keep source wording for checks |
| InvoiceDate | Timestamp | Keep the day and time of entry |
| Quantity | Integer | Quantities can be negative |
| UnitPrice | Decimal with 3 places | Four rows have prices below penny precision |

The Python loader checks the source file hash, sheet name, headers and row count. It loads the original eight fields and the worksheet row number into `raw_lines`. The signed amount is quantity times unit price. A zero price remains zero. Missing amounts stay unavailable.

## Which lines count?

The [classification query](../sql/01_classify.sql) processes the following rules in order. These are analytical choices based on observed codes and descriptions, with the invoice prefix defined by UCI.

| First matching rule | Measurement |
| --- | --- |
| POST, DOT, C2, 23444 | Shipping, either sign |
| 23574 | Packing charge |
| D | Standalone discount |
| M, B | Manual entry or debt adjustment |
| AMAZONFEE, BANK CHARGES, CRUK | Fees or commission |
| S and voucher codes or descriptions | Samples and vouchers, respectively |
| Missing or zero price, inconsistent key, price or sign | Separate exceptions |
| Positive quantity and positive price, invoice without C prefix | Merchandise sale |
| Negative quantity and positive price, invoice with C prefix | Merchandise cancellation |

The target is merchandise sales at recorded prices, before separately posted discounts. Keep charges, standalone discounts and other exceptions in the reconciliation. A credit is counted in its recorded month. The source has no reliable original-order reference or confirmation of a physical return. SKU 23702 (High Resolution Image) remains an item sold at its recorded price. It contributes £3 in October and £24 in November. Code normalization merges case variants only for product aggregation. Raw descriptions remain available even if the displayed product name changes.

## Trace three decisions

| Excel row | Observation | Result |
| --- | --- | --- |
| 383091–383096 | Invoice 569997 has five product lines and a POST line worth £162 | One order, 628 units and £729.40 merchandise sales |
| 156 | C536383 includes one negative unit of 35004C at £4.65 | £4.65 cancellation. The letter in the item code has no bearing on the document type. |
| 624 | Invoice 536414 contains 56 units at £0 and no customer ID | Retain for inspection. No order, revenue or sale units enter the measures. |

The same classifier treats row 143 as a discount, even though its quantity is negative and its invoice starts with C.

## Checks and model

- The 541,909 original lines contain 25,900 document IDs. Of the lines, 527,667 are merchandise sales, 8,701 are cancellations and 5,541 are exceptions.
- Gross merchandise of £10,270,044.733 less £478,694.180 of cancellations plus signed exceptions of −£43,602.619 equals the raw signed value of £9,747,747.934. These are full-file checks, including the partial final month.
- 135,080 rows have no customer ID. Valid transactions remain in sales. Avoid using those rows for customer counts or retention. The monthly export gives their signed net amount separately.
- There are 5,268 repeat copies after the first occurrence across all eight input fields. There is no source line ID. Keep all copies in the primary calculation and test one copy per group separately.
- The date, country and product dimension joins must preserve every merchandise line once. Check for invoices spanning multiple dates or countries before counting invoice rows.
- `fact_merchandise` contains 536,368 item lines. `invoices` groups them into 23,193 documents, including credits. An order requires a positive merchandise sale.
- AOV = gross / orders. ASP = gross / units. UPT = units / orders. Recompute after filtering. In a product slice the numerator covers selected products only. Counting a whole invoice once per item would duplicate multi-item orders.

## Comparing two months

Use the `calendar` and `last_28_days` views separately. The latter uses 4–31 October and 3–30 November, aligning weekday counts. Filter one market, or use the precomputed `All markets` total. Summing the retailer row with the country rows double counts sales.

| Effect | Calculation |
| --- | --- |
| Orders | (November orders − October orders) × October AOV |
| Basket | (November AOV − October AOV) × November orders |
| Cancellations | October cancellations − November cancellations |

This ordering assigns the interaction to basket size. If either month has zero orders, the order and basket effects are undefined and their fields stay blank. Net change is still reported. SQL calculates with unrounded AOV. In the CSV, the order component is rounded to pennies and any rounding difference goes to the basket component.

**A hand check.** Start with 100 orders at £50, less £200 in credits. Move to 110 orders at £48, less £300. The £180 increase from £4,800 to £4,980 splits into +£500 from orders, −£220 from basket and −£100 from cancellations. This example also runs as an offline test.

Inspect the [SQL](../sql/03_bridge.sql), [monthly results](../results/monthly.csv) and [sensitivity checks](../results/sensitivity.csv) to reproduce the calculation.
