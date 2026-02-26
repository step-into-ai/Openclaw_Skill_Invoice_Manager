---
name: gmail-invoice-bookkeeper
description: Verarbeite Eingangsrechnungen aus Gmail von einer Whitelist erlaubter Absender, extrahiere steuerrelevante Felder, validiere Daten, erkenne Dubletten und schreibe Datensätze über eine DB-Adapter-Schicht (Standard: NocoDB). Verwende bei Anfragen wie „check mal im Postfach nach einer Rechnung“, „prüfe Rechnungen“, „verarbeite Eingangsrechnungen“, inklusive manuellem Lauf oder periodischem 10-Minuten-Check zwischen 08:00–20:00.
---

# Gmail Invoice Bookkeeper

## Konfiguration

1. Nutze die bestehende Gmail-Env:
   - `/home/Benny/.config/clawdbot/secrets/gmail-stepinto.env`
2. Setze Skill-Config in `data/config.json`.
3. Lege DB-Ziel fest:
   - `adapter: nocodb` (Standard)
   - optional `adapter: sqlite` für lokale Tests

## Standard-Flow

1. Starte Lauf:
   - `python3 scripts/run_invoice_ingest.py --config data/config.json`
2. Das Script:
   - lädt ungelesene Inbox-Mails mit Anhang
   - filtert strikt über Whitelist-Absender
   - liest Anhänge (pdf/txt/xml/csv/jpg/png/zip; OCR optional)
   - extrahiert steuerrelevante Felder
   - validiert Plausibilität
   - prüft Dubletten (`vendor_name + invoice_number`)
   - schreibt in DB
   - setzt Gmail-Labels (`invoice/processed`, `invoice/review`, `invoice/error`)
3. Bei Datensätzen mit Status `review_needed` oder `error`:
   - melde dem User kurz, welche Felder fehlen/unklar sind
   - frage gezielt nach, ob fehlende Felder wichtig sind

## Manueller Trigger

Bei freier Sprache wie:
- „check mal im Postfach nach einer Rechnung“
- „prüfe bitte Rechnungen“

führe denselben Script-Run aus und gib eine kurze Zusammenfassung aus.

## Zeitplan (08:00–20:00, alle 10 Minuten)

Empfohlener OpenClaw-Cronjob (isolated agentTurn), Cron-Expr:
- `*/10 8-20 * * *`

Job-Nachricht sollte enthalten:
- „Reminder: Prüfe jetzt Gmail-Eingangsrechnungen mit gmail-invoice-bookkeeper …“

## Wichtige Regeln

- Nur whitelisted Absender verarbeiten.
- Dubletten werden **nicht** überschrieben (skip + Hinweis).
- Bei fehlenden Pflichtfeldern: `review_needed` setzen, nicht raten.
- Dieser Skill funktioniert nur mit eigener Gmail-Adresse + gültigem OAuth Refresh Token.

## Referenzen

- Datenfelder: `references/fields.md`
- DB-Adapter: `references/db-adapter.md`
- Installation/Test: `README.md`
