#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Collects live gym counts straight from the Connect2 data service (the same one the
gym page calls) and appends one row to main_data.csv in the same format as before.
Standalone: does not need gym_helpers.py. Run by the GitHub Action.
"""

import json
import os
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import requests

API_KEY = "355de24d-d0e4-4262-ae97-bc0c78b92839"
API_URL = "https://goboardapi.azurewebsites.net/api/FacilityCount/GetCountsByAccount"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
}

CSV_FILE = 'main_data.csv'
SAMPLE_FILE = 'api_sample.json'
ET = ZoneInfo("America/New_York")

# text to look for in a record -> short name used in the CSV
GYM_KEYWORDS = {'Helen Newman': 'Helen Newman',
                'Noyes': 'Noyes',
                'Teagle Down': 'Teagle Down',
                'Teagle Up': 'Teagle Up',
                'Toni Morrison': 'Toni Morrison'}
GYMS = list(GYM_KEYWORDS.values())

COLUMNS = ['Day of the Week', 'Date']
for _gym in GYMS:
    COLUMNS += ['Time - ' + _gym, _gym]


def fetch_records():
    r = requests.get(API_URL, params={'AccountAPIKey': API_KEY}, headers=HEADERS, timeout=20)
    print("API status:", r.status_code, "| length:", len(r.text))
    r.raise_for_status()
    data = r.json()
    if isinstance(data, dict):                 # in case the list is wrapped in an object
        for v in data.values():
            if isinstance(v, list):
                data = v
                break
    if not isinstance(data, list):
        print("Unexpected response shape:", str(data)[:300])
        return []
    return data


def match_gym(rec):
    """Find which gym a record is by looking for its name in any text field."""
    for v in rec.values():
        if isinstance(v, str):
            low = v.lower()
            for kw, gym in GYM_KEYWORDS.items():
                if kw.lower() in low:
                    return None if 'court' in low else gym
    return None


def get_timestamp(rec):
    """Find the 'last updated' time. Returns a timezone-aware Eastern timestamp or None."""
    keys = [k for k in rec if any(s in k.lower() for s in ('update', 'date', 'time'))]
    keys.sort(key=lambda k: 0 if 'update' in k.lower() else 1)
    for k in keys:
        v = rec[k]
        if not isinstance(v, str) or not v.strip():
            continue
        try:
            ts = pd.to_datetime(v)
        except (ValueError, TypeError):
            continue
        if pd.isna(ts):
            continue
        if ts.tzinfo is None:
            ts = ts.tz_localize(ET, ambiguous=True, nonexistent='shift_forward')
        else:
            ts = ts.tz_convert(ET)
        return ts
    return None


def build_row(records):
    now = datetime.now(ET)
    row = {c: '' for c in COLUMNS}
    unmatched = 0
    for rec in records:
        if not isinstance(rec, dict):
            continue
        gym = match_gym(rec)
        if gym is None:
            unmatched += 1
            continue
        count = rec.get('LastCount')
        ts = get_timestamp(rec)
        if count is None or ts is None:
            print(f"Skipped {gym}: missing count or time. Keys: {list(rec.keys())}")
            continue
        if ts > now + pd.Timedelta(minutes=15):
            print(f"Skipped {gym}: time {ts} is in the future (the service may report UTC).")
            continue
        if ts.date() != now.date():            # old reading, e.g. gym closed today
            print(f"Skipped {gym}: reading is from {ts.date()}, not today.")
            continue
        try:
            count = int(float(count))
        except (TypeError, ValueError):
            print(f"Skipped {gym}: count {count!r} is not a number.")
            continue
        row['Time - ' + gym] = ts.strftime('%I:%M %p')
        row[gym] = count
        if not row['Date']:
            row['Day of the Week'] = ts.strftime('%A')
            row['Date'] = ts.strftime('%m/%d/%Y')
        print(f"{gym}: count {count} at {ts.strftime('%m/%d/%Y %I:%M %p')}")
    print(f"Records not matched to a gym: {unmatched}")
    return row


def drop_stale(row, df):
    """Blank out a gym whose time equals its last saved reading today."""
    for gym in GYMS:
        tcol = 'Time - ' + gym
        if not row[tcol] or tcol not in df.columns:
            continue
        prev = df[(df['Date'] == row['Date']) & df[tcol].notna()]
        if not prev.empty and prev[tcol].iloc[-1] == row[tcol]:
            row[tcol] = ''
            row[gym] = ''


def append_row(row):
    exists = os.path.exists(CSV_FILE)
    if exists:
        with open(CSV_FILE, 'rb+') as f:      # make sure the file ends with a newline
            f.seek(0, os.SEEK_END)
            if f.tell() > 0:
                f.seek(-1, os.SEEK_END)
                if f.read(1) != b'\n':
                    f.write(b'\n')
    pd.DataFrame([row], columns=COLUMNS).to_csv(
        CSV_FILE, mode='a', header=not exists, index=False)


def run_gym():
    try:
        records = fetch_records()
    except (requests.RequestException, ValueError) as e:
        print(f"Could not get gym data: {e}")
        return

    print("Records returned:", len(records))
    print("First 2 raw records:", json.dumps(records[:2], default=str)[:1200])
    if records and not os.path.exists(SAMPLE_FILE):     # saved once so we can inspect the format
        with open(SAMPLE_FILE, 'w', encoding='utf-8') as f:
            json.dump(records[:8], f, indent=2, default=str)

    row = build_row(records)

    if os.path.exists(CSV_FILE):
        df = pd.read_csv(CSV_FILE, dtype=str)
    else:
        df = pd.DataFrame(columns=COLUMNS)
    drop_stale(row, df)

    if any(row[c] != '' for c in COLUMNS[2:]):
        append_row(row)
        print("Saved a new row.")
    else:
        print("Nothing new to save.")


if __name__ == '__main__':
    hour = datetime.now(ET).hour
    if hour >= 6:
        run_gym()
    else:
        print("Outside 6 AM-midnight Eastern; nothing to do.")
