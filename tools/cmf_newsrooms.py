#!/usr/bin/env python3
"""Inspect candidate official CMF newsrooms without writing issue files.

Usage: python3 tools/cmf_newsrooms.py
Each candidate and its obvious alternate is tried with a 15-second deadline.
Unavailable or empty pages are reported and skipped; no bypass is attempted.
Headlines with interiors/materials terms sort first; finance remains visible.
Headlines are listed when exposed as links in the fetched HTML.
Review the headline and source page before selecting a story.
A successful fetch does not guarantee that the site exposes usable headlines.
"""
from html.parser import HTMLParser
import re
import subprocess
import sys
import urllib.parse

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130.0 Safari/537.36'
SOURCES = {
    'Antolin': ['https://www.antolin.com/en/notas-de-prensa', 'https://www.antolin.com/en/press-room-home'],
    # Forvia press and newsroom returned 403 (Access Denied).
    'Toyota Boshoku': ['https://www.toyota-boshoku.com/global/news/', 'https://www.toyota-boshoku.com/us/news/release/'],
}
PREFERRED = re.compile(r'interior|material|lighting|seat|hmi|cockpit|recycl|sustainab|textile|fabric|trim|colour|color|product|technology|design|plant|headliner|audio', re.I)

class Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.divs = []; self.current = None; self.rows = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'div': self.divs.append(a.get('class', '').split())
        if tag == 'a' and a.get('href'):
            self.current = [a['href'], [], {c for classes in self.divs for c in classes}]

    def handle_data(self, data):
        if self.current is not None: self.current[1].append(data)

    def handle_endtag(self, tag):
        if tag == 'a' and self.current is not None:
            href, words, classes = self.current
            self.rows.append((href, ' '.join(' '.join(words).split()), classes)); self.current = None
        if tag == 'div' and self.divs: self.divs.pop()

def parse(raw, base):
    parser = Links(); parser.feed(raw); seen = set(); out = []
    host = urllib.parse.urlsplit(base).hostname
    for href, title, classes in parser.rows:
        url = urllib.parse.urljoin(base, href); parts = urllib.parse.urlsplit(url)
        if parts.hostname != host or not href or href.startswith('#') or len(title) < 20: continue
        if host == 'www.antolin.com':
            if 'views-field-title' not in classes: continue
        elif host == 'www.toyota-boshoku.com':
            if re.fullmatch(r'/global/news/[^/]+\.php', parts.path, re.I):
                if 'u-newsList__item' not in classes: continue
            elif not re.search(r'^/us/news/release/.+', parts.path, re.I): continue
        elif not re.search(r'news|press|release|article', parts.path, re.I): continue
        if re.fullmatch(r'news|topics|exhibition information|past exhibitions|news release|skip to main content', title, re.I): continue
        if url in seen: continue
        seen.add(url); out.append((title, url))
    return sorted(out, key=lambda x: not bool(PREFERRED.search(x[0])))

def fetch(url):
    r = subprocess.run(['curl', '-sSL', '-m', '15', '-A', UA, '-w', '\n%{http_code}', url], capture_output=True, timeout=16, check=True)
    body, status = r.stdout.rsplit(b'\n', 1)
    if status != b'200' or not body.strip(): raise ValueError(f'HTTP {status.decode()} or empty body')
    return body.decode('utf-8', 'replace')

def main():
    for name, urls in SOURCES.items():
        for url in urls:
            try:
                rows = parse(fetch(url), url)
                if not rows: raise ValueError('no usable headlines')
                print(f'{name}: OK {url}')
                for title, link in rows[:30]: print(f'  {title} — {link}')
                break
            except Exception as e: print(f'{name}: skipped {url}: {e}', file=sys.stderr)
        else: print(f'{name}: no working newsroom', file=sys.stderr)

if __name__ == '__main__': main()
