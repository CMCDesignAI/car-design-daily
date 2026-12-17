#!/usr/bin/env python3
"""Review recent published vehicle topics before selecting 01 stories.

Usage: python3 tools/recent_car_topics.py --date 2026-12-04
Add --ignore-date 2026-12-04 to simulate selection before that issue.
Add repeated --check 'candidate title' arguments to flag candidates.
Checks compare the prior 30 days and include --date unless ignored.
REPEAT_BUT_NEW_INFO is a prompt for editorial verification, not proof.
Matching is heuristic; inspect the printed titles and check uncertain names manually.
The command reads issue data only and never writes to it.
"""
import argparse
import datetime as dt
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent.parent
SECTIONS = ('design_news', 'cmf', 'autodesign', 'knowledge')
ALIASES = {'魏牌藍山': r'魏牌\s*藍山|藍山|\b(?:wey\s+)?blue\s+mountain\b',
           '911 GT3': r'\b(?:porsche\s+)?911\s*gt3\b'}
# Specific Latin model names, including alphanumeric nameplates; avoid single generic words.
MODEL = re.compile(r'\bBMW\s+M\s*\d+\s*[A-Za-z]*\b|\bJaguar\s+Type\s+\d+\b|\b(?:VW|Volkswagen)\s+ID\.\s*\d+\b|\b(?:Porsche\s+)?911\s+GT3\b|\b(?:Mercedes-AMG|Corvette|Bentley|Škoda|Skoda|Citroën|Citroen|Xiaomi|Microlino|iCaur|Cupra|MINI|Smart|Zeekr|Hyundai|BMW|Audi|Lexus|Mercedes-Benz|Porsche|Toyota|Honda|Ford|Volkswagen|VW|Polestar|Kia|Nissan|Fiat|Volvo|Jaguar|Genesis|Mazda|Subaru|Cadillac|Chevrolet|Rivian|Lucid|Peugeot|Renault|Dacia|Jeep|Lotus|Maserati|Ferrari|Lamborghini|Mitsubishi|Suzuki|BYD|Zeekr|Omoda|Lepas|KTM)\s+[A-Za-z0-9][A-Za-z0-9.-]*(?:\s+(?:GT3|GTI|Sport|Cross|HyCross|Santa\s+Fe|Fe))?', re.I)
NEW_INFO = re.compile(r'(?:售價|價格|定價|售\s*價|price|priced|msrp)\s*(?:為|公布|公佈|從|:|：|\$|€|£|\d)|(?:上市|launch(?:ed|es)?|on sale).{0,12}(?:\d|正式|開始)|(?:規格|spec(?:ification)?s?).{0,12}(?:公布|公佈|確認|revealed|\d)|\b\d+(?:\.\d+)?\s*(?:kwh|hp|kw|ps|公里|km)\b', re.I)

def keys(title):
    found = {key for key, pattern in ALIASES.items() if re.search(pattern, title, re.I)}
    # Latin nameplate leading a 'Name：description' title (catches brands missing from MODEL, e.g. Microverdi).
    lead = re.match(r'^(?:(?:19|20)\d{2}\s+)?([A-Za-z][A-Za-z0-9.\-×]*(?:\s+[A-Za-z0-9×][A-Za-z0-9.\-]*){0,3})\s*[：:]', title)
    if lead and len(lead.group(1)) >= 4: found.add(re.sub(r'\s+', ' ', lead.group(1)).casefold())
    for m in MODEL.finditer(title):
        name = re.sub(r'\s+', ' ', m.group()).strip()
        model = name.split(maxsplit=1)[-1].casefold()
        if re.fullmatch(r'(?:19|20)\d{2}|[a-z]|id\.|type|paints', model): continue
        if re.search(ALIASES['911 GT3'], name, re.I): found.add('911 GT3')
        elif not re.match(r'^(?:Porsche\s+)?911$', name, re.I): found.add(name.casefold())
    return found

def recent(date, ignored=(), root=ROOT):
    day = dt.date.fromisoformat(date); rows = {}
    for path in sorted((root/'issues').glob('????-??-??/data.json')):
        try: issue = dt.date.fromisoformat(path.parent.name)
        except ValueError: continue
        if not 0 <= (day-issue).days <= 30 or issue.isoformat() in ignored: continue
        data = json.loads(path.read_text(encoding='utf-8'))
        for section in SECTIONS:
            for item in data.get(section, []):
                if not isinstance(item, dict): continue
                title = item.get('title', '')
                for key in keys(title): rows.setdefault(key, []).append((issue.isoformat(), section, title))
    return rows

def check(title, rows):
    matches = sorted(keys(title) & rows.keys())
    if not matches: return 'NEW', []
    # Require a concrete number absent from all matching prior titles; still needs human review.
    numbers = set(re.findall(r'\d+(?:\.\d+)?', title)) - set(re.findall(r'\d+(?:\.\d+)?', ' '.join(key for key in matches)))
    previous = ' '.join(row[2] for key in matches for row in rows[key])
    novel = any(not re.search(r'(?<!\d)' + re.escape(n) + r'(?!\d)', previous) for n in numbers)
    return ('REPEAT_BUT_NEW_INFO' if NEW_INFO.search(title) and novel else 'REPEAT'), matches

def main():
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument('--date', required=True); ap.add_argument('--ignore-date', action='append', default=[]); ap.add_argument('--check', action='append', default=[])
    a = ap.parse_args(); rows = recent(a.date, a.ignore_date)
    for key, occurrences in sorted(rows.items()):
        print(f"{key}: " + ' | '.join(f'{date} {section} {title}' for date, section, title in occurrences))
    for title in a.check:
        flag, matches = check(title, rows); print(f"{flag}\t{title}" + (f" ({', '.join(matches)})" if matches else ''))

if __name__ == '__main__': main()
