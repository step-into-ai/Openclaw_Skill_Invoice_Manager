#!/usr/bin/env python3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from extractors.field_extractor import extract_fields, validate_record

sample = '''
Muster GmbH
Rechnungsnummer: RE-2026-101
Rechnungsdatum: 24.02.2026
Fälligkeit: 10.03.2026
Netto: 100,00
MwSt 19%: 19,00
Gesamtbetrag: 119,00 EUR
IBAN: DE89370400440532013000
USt-IdNr.: DE123456789
'''

rec = extract_fields(sample)
rec = validate_record(rec, ['vendor_name', 'invoice_number', 'invoice_date', 'total_amount', 'currency'])
print(rec)
