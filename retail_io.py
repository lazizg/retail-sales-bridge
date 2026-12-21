"""Read UCI's Excel export once. Keep IDs as text and preserve the Excel row number."""
import csv
import hashlib
import shutil
import tempfile
import urllib.request
import zipfile
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from python_calamine import CalamineWorkbook

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
SOURCE = DATA / 'raw' / 'Online Retail.xlsx'
URL = 'https://archive.ics.uci.edu/static/public/352/online+retail.zip'
SHA256 = '43465a06f2ccf7c8b5bd2892bc7defb52f97487934fe93b16ae4c3936424676d'
HEADER = ['InvoiceNo', 'StockCode', 'Description', 'Quantity', 'InvoiceDate',
          'UnitPrice', 'CustomerID', 'Country']


def verify(path):
    with path.open('rb') as f:
        digest = hashlib.file_digest(f, 'sha256').hexdigest()
    if digest != SHA256:
        raise ValueError(f'Workbook differs from the reference snapshot ({digest}). '
                         'Keep the original and check the source before rebuilding.')


def source_file():
    """Reuse the raw snapshot. Read only the expected member of the UCI archive."""
    if SOURCE.exists():
        verify(SOURCE)
        return SOURCE
    SOURCE.parent.mkdir(parents=True, exist_ok=True)
    print('Downloading the public UCI Online Retail workbook...', flush=True)
    with tempfile.TemporaryDirectory(dir=SOURCE.parent) as folder:
        archive = Path(folder) / 'uci.zip'
        incoming = Path(folder) / SOURCE.name
        with urllib.request.urlopen(URL, timeout=120) as response, archive.open('wb') as f:
            shutil.copyfileobj(response, f)
        with zipfile.ZipFile(archive) as z, z.open(SOURCE.name) as xlsx, incoming.open('wb') as f:
            shutil.copyfileobj(xlsx, f)
        verify(incoming)
        incoming.replace(SOURCE)
    return SOURCE


def as_text(value):
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value) if value is not None else ''


def stage_excel(source, csv_path):
    book = CalamineWorkbook.from_path(str(source))
    sheet = book.get_sheet_by_name('Online Retail')
    rows = sheet.iter_rows()
    if sheet.start != (0, 0) or next(rows) != HEADER:
        raise ValueError('Expected the eight UCI columns in A1:H1')
    count = 0
    with csv_path.open('w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        for row_no, row in enumerate(rows, 2):
            invoice, stock, label, qty, stamp, price, customer, country = row
            if not isinstance(stamp, datetime) or qty != int(qty):
                raise ValueError(f'Invalid date or quantity in Excel row {row_no}')
            if price not in ('', None) and Decimal(str(price)).as_tuple().exponent < -3:
                raise ValueError(f'Unexpected unit price precision in Excel row {row_no}')
            writer.writerow([row_no, as_text(invoice), as_text(stock), as_text(label),
                             int(qty), stamp.isoformat(sep=' '), price, as_text(customer), country])
            count += 1
    return count


def load_excel(db, book, folder):
    path = Path(folder) / 'lines.csv'
    count = stage_excel(book, path)
    db.execute("""
        CREATE TABLE raw_lines (
            source_row INTEGER PRIMARY KEY, invoice_no VARCHAR, stock_code VARCHAR,
            description VARCHAR, quantity INTEGER, invoice_at TIMESTAMP,
            unit_price DECIMAL(15,3), customer_id VARCHAR, country VARCHAR
        )
    """)
    db.execute("""
        INSERT INTO raw_lines
        SELECT * FROM read_csv(?, header = false, auto_detect = false, delim = ',',
            quote = '"', escape = '"', columns = {
            'source_row':'INTEGER', 'invoice_no':'VARCHAR', 'stock_code':'VARCHAR',
            'description':'VARCHAR', 'quantity':'INTEGER', 'invoice_at':'TIMESTAMP',
            'unit_price':'DECIMAL(15,3)', 'customer_id':'VARCHAR', 'country':'VARCHAR'})
    """, [str(path)])
    if db.execute('SELECT count(*) FROM raw_lines').fetchone()[0] != count:
        raise ValueError('Staged row count does not match the workbook')
    return count
