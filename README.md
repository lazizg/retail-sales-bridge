# Retail sales bridge

**What changed between October and November 2011?** Net merchandise sales rose **£369,764.83 (+34.8%)** across the retailer. Order count increased from 2,005 to 2,751 while average order value fell from £551.89 to £529.75.

[Monthly numbers](results/monthly.csv) · [Country contributions](results/bridge.csv) · [Robustness checks](results/sensitivity.csv) · [Measurement rules](docs/measurement.md)

## Where the increase came from

| Step | Effect | Running net sales |
| --- | ---: | ---: |
| October | | £1,062,557.66 |
| 746 additional orders at October's average basket | +£411,711.01 | £1,474,268.67 |
| Lower basket value across November orders | −£60,920.30 | £1,413,348.37 |
| Lower recorded cancellations | +£18,974.12 | £1,432,322.49 |
| **November** | **+£369,764.83 overall** | **£1,432,322.49** |

### Start the review in the UK

The UK accounted for **+£386,253.19**. All other markets together offset £16,488.36 of that gain. The Netherlands (−£14,738.64) and Australia (−£10,081.81) had the largest declines.

Check whether UK order growth reflects a different sales channel or a change in how orders are recorded before treating it as customer acquisition. Across the retailer, net merchandise value on lines with no customer ID grew from £100,697.96 to £314,040.20. Both of November's largest orders lack customer IDs. The export cannot tell us why.

**Do large orders explain everything?** Removing each month's largest positive merchandise invoice still leaves a £339,029.89 increase. Comparing just the last 28 days of each month gives +£368,952.18. These are historical comparisons. Holiday timing and a change in product mix remain plausible explanations.

### A small market tells a different story

Denmark's net sales rose from £1,240.11 to £2,699.57 despite orders falling from three to two. One November order contributed £1,794.05. An independent Excel calculation for all 112 Danish source rows is the acceptance check for the Python and SQL pipeline.

## Reproduce the analysis

Use Python 3.11–3.13. On macOS or Linux, run from the project root.

```sh
./run.command
```

The launcher creates a local virtual environment, installs pinned packages, runs the offline tests and executes the pipeline. The first build downloads the [public UCI snapshot](https://archive.ics.uci.edu/dataset/352/online+retail) if it is missing and checks the workbook hash. The Excel file and local DuckDB database stay outside Git.

Alternatively, run the steps separately.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python pipeline.py
```

On Windows, create the environment with `py -3 -m venv .venv` and activate it in PowerShell with `.venv\Scripts\Activate.ps1`. Use the same last three commands.

| Stage | What to inspect |
| --- | --- |
| Import | [Workbook reader](retail_io.py) keeps IDs as text and preserves original Excel row numbers. |
| Classification | [Line rules](sql/01_classify.sql) distinguish item sales, cancellations, shipping and adjustments. |
| Monthly model | [Invoice totals](sql/02_months.sql) prevent multi-item baskets from inflating order counts. |
| Analysis | [Sales bridge](sql/03_bridge.sql) compares order count, basket value and credits in two date windows. |
| Validation | [Assertions](checks.py) reconcile totals and stop a bad build before replacing the previous results. |

Open `data/retail.duckdb` in a DuckDB client and try the [five example queries](examples.sql). The [profile](results/profile.csv) and [line audit](results/line_audit.csv) cover the entire workbook. The monthly and bridge CSVs include a precomputed **All markets** row. Filter to one period view and one market level before summing.

Automated tests use synthetic invoice lines on push and pull request. Run the workflow manually to rebuild the public snapshot and compare the five exports with Git. The [BI dashboard](https://github.com/lazizg/retail-sales-bridge/issues/3) is the next project stage.

## Source and scope

Daqing Chen (2015), [Online Retail](https://doi.org/10.24432/C5BW33), UCI Machine Learning Repository, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This project classifies and aggregates the original transactions. Merchandise net sales subtract recorded item credits from gross item sales. Shipping, stand-alone discounts, fees and manual adjustments are reconciled separately. The source does not establish profit, cash settlement or a physical return.
