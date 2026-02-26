#!/usr/bin/env python3
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from gmail_api import load_env, get_access_token, api_get, api_post, ensure_label
from extractors.attachment_reader import decode_attachment_data, extract_text_from_attachment
from extractors.field_extractor import extract_fields, validate_record
from db_adapters.sqlite_adapter import SQLiteAdapter
from db_adapters.nocodb_adapter import NocoDBAdapter


def sender_email(from_header: str) -> str:
    m = re.search(r'<([^>]+)>', from_header or '')
    if m:
        return m.group(1).strip().lower()
    return (from_header or '').strip().lower()


def get_headers(msg):
    out = {}
    for h in msg.get('payload', {}).get('headers', []):
        out[h.get('name', '').lower()] = h.get('value', '')
    return out


def pick_adapter(cfg, override=None):
    name = override or cfg.get('adapter', 'nocodb')
    if name == 'sqlite':
        return SQLiteAdapter(cfg['sqlite']['path'])
    if name == 'nocodb':
        nc = cfg['nocodb']
        return NocoDBAdapter(
            nc['url'],
            nc.get('api_token', ''),
            nc['table_name'],
            nc.get('api_token_env_path'),
            nc.get('api_token_env_key'),
        )
    raise ValueError(f'Unknown adapter: {name}')


def iter_parts(payload):
    if not payload:
        return
    if payload.get('parts'):
        for p in payload['parts']:
            yield from iter_parts(p)
    else:
        yield payload


def fetch_attachment(token, message_id, attachment_id):
    data = api_get(token, f'users/me/messages/{message_id}/attachments/{attachment_id}')
    return decode_attachment_data(data)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', default='data/config.json')
    ap.add_argument('--adapter', choices=['nocodb', 'sqlite'], default=None)
    args = ap.parse_args()

    cfg = json.loads(Path(args.config).read_text())
    gmail_cfg = load_env(cfg['gmail_env_path'])
    token = get_access_token(gmail_cfg)

    adapter = pick_adapter(cfg, args.adapter)
    adapter.setup()

    labels_cfg = cfg['gmail']['labels']
    label_ids = {k: ensure_label(token, v) for k, v in labels_cfg.items()}

    q = cfg['gmail'].get('query', 'is:unread in:inbox has:attachment')
    resp = api_get(token, 'users/me/messages', {
        'q': q,
        'maxResults': cfg['gmail'].get('max_results', 25)
    })
    messages = resp.get('messages', [])

    whitelist = {x.lower() for x in cfg.get('whitelist_senders', [])}
    required_fields = cfg.get('required_fields', [])
    ocr_config = {
        'enabled': cfg.get('ocr_enabled', True),
        'max_pages': cfg.get('ocr_max_pages', 2),
        'dpi': cfg.get('ocr_dpi', 150),
    }

    summary = {
        'checked': 0,
        'processed': 0,
        'review_needed': 0,
        'duplicate_skipped': 0,
        'error': 0,
        'ignored_not_whitelisted': 0,
    }

    for m in messages:
        summary['checked'] += 1
        mid = m['id']
        full = api_get(token, f'users/me/messages/{mid}', {'format': 'full'})
        headers = get_headers(full)
        sender = sender_email(headers.get('from', ''))

        if sender not in whitelist:
            summary['ignored_not_whitelisted'] += 1
            continue

        try:
            parts = list(iter_parts(full.get('payload')))
            attachments = []
            for p in parts:
                filename = p.get('filename') or ''
                body = p.get('body', {})
                if filename and body.get('attachmentId'):
                    data = fetch_attachment(token, mid, body['attachmentId'])
                    attachments.append((filename, data))
                elif filename and body.get('data'):
                    attachments.append((filename, decode_attachment_data(body)))

            if not attachments:
                raise RuntimeError('Keine Anhänge gefunden')

            for filename, data in attachments:
                text = extract_text_from_attachment(filename, data, ocr_config=ocr_config)
                rec = extract_fields(text)
                rec['source_message_id'] = mid
                rec['source_attachment_name'] = filename

                if adapter.find_duplicate(rec.get('vendor_name') or '', rec.get('invoice_number') or ''):
                    rec['status'] = 'duplicate_skipped'
                    rec['review_notes'] = 'Duplicate erkannt über vendor_name + invoice_number'
                    summary['duplicate_skipped'] += 1
                else:
                    rec = validate_record(rec, required_fields)
                    if rec['status'] == 'review_needed':
                        summary['review_needed'] += 1
                    else:
                        summary['processed'] += 1

                adapter.insert_invoice(rec)

                status = rec['status']
                if status == 'processed':
                    add = [label_ids['processed']]
                elif status == 'review_needed':
                    add = [label_ids['review']]
                elif status == 'duplicate_skipped':
                    add = [label_ids['review']]
                else:
                    add = [label_ids['error']]

                remove = []
                if cfg['gmail'].get('mark_as_read', True):
                    remove.append('UNREAD')
                api_post(token, f'users/me/messages/{mid}/modify', {'addLabelIds': add, 'removeLabelIds': remove})

        except Exception as e:
            summary['error'] += 1
            api_post(token, f'users/me/messages/{mid}/modify', {
                'addLabelIds': [label_ids['error']],
                'removeLabelIds': []
            })
            print(f'[ERROR] message={mid} sender={sender}: {e}')

    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
