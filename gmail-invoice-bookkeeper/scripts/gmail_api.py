#!/usr/bin/env python3
import json
from pathlib import Path
import requests


def load_env(path):
    vals = {}
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        k, v = line.split('=', 1)
        vals[k.strip()] = v.strip()
    return vals


def get_access_token(cfg):
    r = requests.post('https://oauth2.googleapis.com/token', data={
        'client_id': cfg['GMAIL_CLIENT_ID'],
        'client_secret': cfg['GMAIL_CLIENT_SECRET'],
        'refresh_token': cfg['GMAIL_REFRESH_TOKEN'],
        'grant_type': 'refresh_token',
    }, timeout=20)
    r.raise_for_status()
    return r.json()['access_token']


def api_get(token, path, params=None):
    r = requests.get(
        f'https://gmail.googleapis.com/gmail/v1/{path}',
        headers={'Authorization': f'Bearer {token}'},
        params=params,
        timeout=30,
    )
    r.raise_for_status()
    return r.json()


def api_post(token, path, data=None):
    r = requests.post(
        f'https://gmail.googleapis.com/gmail/v1/{path}',
        headers={'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'},
        data=json.dumps(data or {}),
        timeout=30,
    )
    r.raise_for_status()
    return r.json()


def ensure_label(token, full_name):
    labels = api_get(token, 'users/me/labels').get('labels', [])
    for l in labels:
        if l.get('name') == full_name:
            return l['id']
    created = api_post(token, 'users/me/labels', {
        'name': full_name,
        'labelListVisibility': 'labelShow',
        'messageListVisibility': 'show'
    })
    return created['id']
