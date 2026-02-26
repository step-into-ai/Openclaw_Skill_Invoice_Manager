# DB-Adapter-Schnittstelle

Jeder Adapter muss implementieren:

- `setup()`
- `find_duplicate(vendor_name, invoice_number) -> bool`
- `insert_invoice(record: dict) -> str|int`

## Verhalten

- Duplicate (`vendor_name + invoice_number`) => kein Update, sondern `duplicate_skipped`
- DB-Fehler => Status `error`
- NocoDB ist Standardadapter; SQLite dient als lokaler Testadapter
