import sqlite3
from pathlib import Path
from db_adapters.base import DBAdapter


class SQLiteAdapter(DBAdapter):
    def __init__(self, db_path: str):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row

    def setup(self):
        self.conn.execute(
            '''
            CREATE TABLE IF NOT EXISTS invoices_inbound (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              vendor_name TEXT,
              vendor_address TEXT,
              vendor_vat_id TEXT,
              vendor_tax_number TEXT,
              invoice_number TEXT,
              invoice_date TEXT,
              service_date TEXT,
              due_date TEXT,
              net_amount REAL,
              vat_rate REAL,
              vat_amount REAL,
              total_amount REAL,
              currency TEXT,
              iban TEXT,
              bic TEXT,
              payment_reference TEXT,
              invoice_type TEXT,
              source_message_id TEXT,
              source_attachment_name TEXT,
              extraction_confidence REAL,
              status TEXT,
              review_notes TEXT,
              created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
            '''
        )
        self.conn.execute('CREATE INDEX IF NOT EXISTS idx_vendor_invoice ON invoices_inbound(vendor_name, invoice_number)')
        self.conn.commit()

    def find_duplicate(self, vendor_name: str, invoice_number: str) -> bool:
        cur = self.conn.execute(
            'SELECT 1 FROM invoices_inbound WHERE vendor_name = ? AND invoice_number = ? LIMIT 1',
            (vendor_name or '', invoice_number or ''),
        )
        return cur.fetchone() is not None

    def insert_invoice(self, record: dict):
        keys = sorted(record.keys())
        placeholders = ','.join(['?'] * len(keys))
        sql = f"INSERT INTO invoices_inbound ({','.join(keys)}) VALUES ({placeholders})"
        values = [record[k] for k in keys]
        cur = self.conn.execute(sql, values)
        self.conn.commit()
        return cur.lastrowid
