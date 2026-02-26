import requests
from pathlib import Path
from db_adapters.base import DBAdapter


def _load_env_value(path: str, key: str):
    p = Path(path)
    if not p.exists():
        return None
    for line in p.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        k, v = line.split('=', 1)
        if k.strip() == key:
            return v.strip()
    return None


class NocoDBAdapter(DBAdapter):
    def __init__(self, url: str, api_token: str, table_name: str, api_token_env_path: str = None, api_token_env_key: str = None):
        self.url = url.rstrip('/')
        self.api_token = api_token or ''
        if not self.api_token and api_token_env_path and api_token_env_key:
            self.api_token = _load_env_value(api_token_env_path, api_token_env_key) or ''
        self.table_name = table_name
        self.headers = {
            'xc-token': self.api_token,
            'Content-Type': 'application/json',
        }

    def _records_url(self):
        return f"{self.url}/api/v2/tables/{self.table_name}/records"

    def setup(self):
        # Tabellenanlage läuft über NocoDB-API/GUI; hier nur Reachability-Check.
        r = requests.get(self._records_url(), headers=self.headers, timeout=20)
        r.raise_for_status()

    def find_duplicate(self, vendor_name: str, invoice_number: str) -> bool:
        where = f"(vendor_name,eq,{vendor_name})~and(invoice_number,eq,{invoice_number})"
        r = requests.get(self._records_url(), headers=self.headers, params={'where': where, 'limit': 1}, timeout=20)
        r.raise_for_status()
        data = r.json()
        rows = data.get('list') or data.get('records') or []
        return len(rows) > 0

    def insert_invoice(self, record: dict):
        r = requests.post(self._records_url(), headers=self.headers, json=record, timeout=20)
        r.raise_for_status()
        data = r.json()
        for key in ('Id', 'id'):
            if key in data:
                return data[key]
        return 'unknown'
