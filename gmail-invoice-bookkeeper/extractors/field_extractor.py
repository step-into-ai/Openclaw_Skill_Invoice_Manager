import re
from datetime import datetime


_MONEY_RE = re.compile(r'(?<!\d)(\d{1,3}(?:[\.,]\d{3})*(?:[\.,]\d{2})|\d+[\.,]\d{2})(?!\d)')


def _first(patterns, text):
    for p in patterns:
        m = re.search(p, text, flags=re.IGNORECASE)
        if m:
            return m.group(1).strip()
    return None


def _to_float(s):
    if not s:
        return None
    s = s.strip().replace(' ', '')

    # If both separators exist: last one is decimal separator
    if ',' in s and '.' in s:
        if s.rfind(',') > s.rfind('.'):
            s = s.replace('.', '').replace(',', '.')
        else:
            s = s.replace(',', '')
    elif ',' in s:
        s = s.replace('.', '').replace(',', '.')
    else:
        # dot-decimal (e.g. 1011.50) or plain integer string
        if s.count('.') > 1:
            parts = s.split('.')
            s = ''.join(parts[:-1]) + '.' + parts[-1]

    try:
        return float(s)
    except Exception:
        return None


def _all_money_values(text: str):
    vals = []
    for m in _MONEY_RE.finditer(text or ''):
        v = _to_float(m.group(1))
        if v is not None:
            vals.append(v)
    return vals


def _normalize_date(s):
    if not s:
        return None
    s = ' '.join(s.strip().split())
    for fmt in (
        '%d.%m.%Y', '%d-%m-%Y', '%Y-%m-%d',
        '%B %d, %Y', '%b %d, %Y',
        '%d %B %Y', '%d %b %Y',
    ):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except Exception:
            pass
    return s


def extract_fields(text: str) -> dict:
    t = text or ''

    invoice_number = _first([
        r'Rechnungs(?:nummer|nr\.?):\s*([A-Za-z0-9][A-Za-z0-9\-_/ ]+)',
        r'Invoice\s*(?:No\.?|Number)\s*:?\s*([A-Za-z0-9][A-Za-z0-9\-_/ ]+)',
    ], t)
    if invoice_number:
        invoice_number = re.sub(r'\s+', '', invoice_number)

    invoice_date = _normalize_date(_first([
        r'Rechnungsdatum:\s*([0-9\.\-]{8,10})',
        r'Invoice Date:\s*([0-9\.\-]{8,10})',
        r'Date of issue\s*([A-Za-z]{3,9}\s+[0-9]{1,2},\s*[0-9]{4})',
        r'Invoice Date\s*([A-Za-z]{3,9}\s+[0-9]{1,2},\s*[0-9]{4})',
    ], t))

    due_date = _normalize_date(_first([
        r'Fällig(?:keit|keitsdatum):\s*([0-9\.\-]{8,10})',
        r'Due Date:\s*([0-9\.\-]{8,10})',
        r'Date due\s*([A-Za-z]{3,9}\s+[0-9]{1,2},\s*[0-9]{4})',
    ], t))

    net = _to_float(_first([
        r'(?:Netto|Zwischensumme|Subtotal)\s*:?[ \t]*([0-9\., ]{3,})',
    ], t))

    vat = _to_float(_first([
        # capture amount after explicit percent labels like "MwSt 19%: 161,50"
        r'(?:MwSt|USt|VAT)\s*[0-9]{1,2}(?:[\.,][0-9]{1,2})?\s*%\s*:?[ \t]*([0-9\., ]{3,})',
        r'(?:MwSt-Betrag|USt-Betrag|VAT Amount)\s*:?[ \t]*([0-9\., ]{3,})',
    ], t))

    total = _to_float(_first([
        r'(?:Brutto|Gesamtbetrag|Total)\s*:?[ \t]*([0-9\., ]{3,})',
    ], t))

    vat_rate = _to_float(_first([
        r'(?:MwSt|USt|VAT)\s*([0-9]{1,2}(?:[\.,][0-9]{1,2})?)\s*%',
    ], t))

    # fallback: if total missing, use largest amount in document
    if total is None:
        money_vals = _all_money_values(t)
        if money_vals:
            total = max(money_vals)

    iban = _first([r'\b([A-Z]{2}[0-9]{2}[A-Z0-9]{11,30})\b'], t)
    bic_match = re.search(r'\b([A-Z]{4}[A-Z]{2}[A-Z0-9]{2}(?:[A-Z0-9]{3})?)\b', t)
    bic = bic_match.group(1) if bic_match else None

    currency = 'EUR' if ('€' in t or 'EUR' in t.upper()) else None

    vendor_vat_id = _first([
        r'(?:USt\s*[- ]?\s*IdNr\.?|Umsatzsteuer[- ]?ID|VAT ID)\s*:?\s*([A-Z0-9\- ]+)',
    ], t)

    vendor_tax_number = _first([
        r'(?:Steuernummer|Tax Number)\s*:?\s*([A-Z0-9\-/ ]+)',
    ], t)

    first_line = next((ln.strip() for ln in t.splitlines() if ln.strip()), '')
    vendor_name = _first([
        r'^(.*(?:GmbH|UG|AG|Ltd\.?|Inc\.?|e\.K\.?|PBC))',
        r'\n\s*([A-Za-z0-9&\.,\- ]{2,80})\s+Bill to',
    ], t if 'Bill to' in t else first_line)

    invoice_type = 'credit_note' if re.search(r'Gutschrift|Credit Note', t, re.I) else 'invoice'

    return {
        'vendor_name': vendor_name,
        'vendor_address': None,
        'vendor_vat_id': vendor_vat_id,
        'vendor_tax_number': vendor_tax_number,
        'invoice_number': invoice_number,
        'invoice_date': invoice_date,
        'service_date': None,
        'due_date': due_date,
        'net_amount': net,
        'vat_rate': vat_rate,
        'vat_amount': vat,
        'total_amount': total,
        'currency': currency,
        'iban': iban,
        'bic': bic,
        'payment_reference': None,
        'invoice_type': invoice_type,
        'extraction_confidence': 0.65,
    }


def validate_record(record: dict, required_fields: list[str]):
    notes = []
    status = 'processed'

    missing = [f for f in required_fields if not record.get(f)]
    if missing:
        status = 'review_needed'
        notes.append(f'Fehlende Pflichtfelder: {", ".join(missing)}')

    net = record.get('net_amount')
    vat = record.get('vat_amount')
    total = record.get('total_amount')
    if net is not None and vat is not None and total is not None:
        if abs((net + vat) - total) > 0.05:
            status = 'review_needed'
            notes.append('Plausibilitätscheck fehlgeschlagen: netto + vat != total')

    record['status'] = status
    record['review_notes'] = '; '.join(notes) if notes else None
    return record
