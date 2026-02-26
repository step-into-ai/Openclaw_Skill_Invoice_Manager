# Gmail Invoice Bookkeeper

OpenClaw-Skill für Eingangsrechnungen aus Gmail:
- nur von erlaubten Absendern (Whitelist)
- OCR + Feldextraktion
- Validierung + Duplicate-Check
- Speicherung über DB-Adapter (Standard: NocoDB)

## Wichtig: Eigene Gmail-Adresse erforderlich

Dieser Skill funktioniert nur mit einer **eigenen Gmail-Adresse**, für die du OAuth2-Zugangsdaten hast (`Client ID`, `Client Secret`, `Refresh Token`).

---

## Installation (Debian/Ubuntu)

### 1) Systempakete für OCR installieren

```bash
sudo apt-get update
sudo apt-get install -y tesseract-ocr tesseract-ocr-deu poppler-utils
```

### 2) Python-Abhängigkeiten installieren

```bash
cd skills/gmail-invoice-bookkeeper
python3 -m pip install --break-system-packages -r requirements.txt
```

> Falls du lieber mit venv arbeitest: `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`

### 3) Konfiguration anlegen

```bash
cp data/config.example.json data/config.json
```

Dann `data/config.json` ausfüllen:
- `gmail_env_path`
- `whitelist_senders`
- NocoDB-Block (`url`, `base_id`, `table_name`)

---

## Secrets

### Gmail (OAuth)

Lege eine Env-Datei an (Pfad wie in `gmail_env_path`):

```env
GMAIL_ACCOUNT=your-mail@gmail.com
GMAIL_CLIENT_ID=...
GMAIL_CLIENT_SECRET=...
GMAIL_REFRESH_TOKEN=...
GMAIL_REDIRECT_URI=https://developers.google.com/oauthplayground
```

### NocoDB Token (nicht hardcoden)

Lege eine Env-Datei an (Pfad wie in `nocodb.api_token_env_path`):

```env
NOCODB_API_TOKEN=...
```

Der Skill liest den Token über:
- `nocodb.api_token_env_path`
- `nocodb.api_token_env_key`

---

## OCR-Settings (VM-schonend)

In `data/config.json`:
- `ocr_enabled: true`
- `ocr_max_pages: 2`
- `ocr_dpi: 150`

Das hält RAM/CPU auf kleinen VMs (z. B. 4 GB) stabil.

---

## Ausführen

### Lokaler Test (SQLite)

```bash
python3 scripts/run_invoice_ingest.py --config data/config.json --adapter sqlite
```

### Produktion mit NocoDB

```bash
python3 scripts/run_invoice_ingest.py --config data/config.json --adapter nocodb
```

---

## GitHub-Hinweis

`data/config.json` ist in `.gitignore`, damit keine lokalen Pfade/IDs/Secrets ins Repo geraten. Für neue Setups immer von `data/config.example.json` starten.
