"""Run the local, full-refresh sales pipeline. No database server is needed."""
import os
import tempfile
from pathlib import Path

import duckdb

from checks import verify_model
from retail_io import DATA, ROOT, load_excel, source_file

MODELS = ['01_classify', '02_months', '03_bridge', '04_quality']
EXPORTS = {
    'profile': 'FROM data_profile',
    'line_audit': "FROM line_audit WHERE line_type <> 'ALL' ORDER BY line_count DESC, line_type",
    'monthly': """SELECT * REPLACE (round(aov_gbp, 6) AS aov_gbp,
                       round(asp_gbp, 6) AS asp_gbp, round(upt, 6) AS upt)
                  FROM monthly ORDER BY period_view, market, month_start""",
    # Round order volume first. Put any fractional-penny balance in the basket term.
    'bridge': """SELECT * REPLACE (
                    round(order_effect_gbp, 2)::DECIMAL(18,2) AS order_effect_gbp,
                    (change_gbp - credit_effect_gbp - round(order_effect_gbp, 2))
                        ::DECIMAL(18,2) AS basket_effect_gbp)
                 FROM bridge ORDER BY period_view, market <> 'All markets',
                 abs(change_gbp) DESC, market""",
    'sensitivity': 'FROM sensitivity ORDER BY scenario',
}


def run_models(db):
    for name in MODELS:
        db.execute((ROOT / 'sql' / f'{name}.sql').read_text(encoding='utf-8'))


def build():
    source = source_file()
    results = ROOT / 'results'
    results.mkdir(exist_ok=True)
    # Build on the same volume as the published files. A failed check leaves the last run intact.
    with tempfile.TemporaryDirectory(dir=DATA) as temp:
        folder = Path(temp)
        warehouse = folder / 'retail.duckdb'
        with duckdb.connect(str(warehouse)) as db:
            print('1/4  Reading Excel and preserving the original row numbers...', flush=True)
            count = load_excel(db, source, folder)
            print(f'2/4  Classifying {count:,} lines and aggregating invoices...', flush=True)
            run_models(db)
            print('3/4  Checking amounts, joins and the Denmark example...', flush=True)
            verify_model(db)
            for name, sql in EXPORTS.items():
                db.sql(sql).write_csv(str(folder / f'{name}.csv'), header=True)
            summary = db.execute("""
                SELECT market, oct_net_gbp, nov_net_gbp, change_gbp
                FROM bridge WHERE period_view = 'calendar'
                 AND market IN ('All markets', 'Denmark') ORDER BY market
            """).fetchall()
        os.replace(warehouse, DATA / warehouse.name)
        for name in EXPORTS:
            os.replace(folder / f'{name}.csv', results / f'{name}.csv')

    print('4/4  Checks passed. Wrote data/retail.duckdb and results/*.csv')
    for market, oct_net, nov_net, change in summary:
        print(f'{market:12}   Oct £{oct_net:,.2f}   Nov £{nov_net:,.2f}   Δ £{change:+,.2f}')


if __name__ == '__main__':
    build()
