#!/usr/bin/env python3
"""Public design-column queue. Fetch, pick JSON writer stubs, commit usage, or status."""
import argparse
import collections
import datetime as dt
import email.utils
import html
from html.parser import HTMLParser
import itertools
import json
import os
import shutil
import subprocess
from pathlib import Path
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
Q = ROOT / 'data/columns_queue.json'
LOG = ROOT / 'data/columns_log.json'
WEEKLY_STATE = ROOT / 'data/columns_weekly_state.json'
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36'}
AD = 'Auto&Design'
DTW = 'Driven to Write'
HAG = 'Hagerty Media'
CJ = 'カー・アンド・ドライバー Japan'
AJ = 'AUTOCAR JAPAN'
RG = 'Renault Group'
CH = 'Porsche Christophorus'
BB = 'BMWBLOG'
AJ_SERIES = 'https://www.autocar.jp/series/column21'
RG_LISTING = 'https://www.renaultgroup.com/en/magazine/our-group-news/'
CH_HOME = 'https://christophorus.porsche.com/en/'
DESIGN_JA = r'デザイナー|デザイン|造形|スケッチ|インタビュー'
CJ_DESIGN_TITLE = r'デザイナー|造形|スケッチ|カーデザイン|デザインを語|デザインの'
DESIGN_EN = r'\bdesign(?:s|ers?|ed|ing)?\b'
BMW_NEWS = (r'\b(?:leak(?:s|ed)?|trademark filing|crackdown|debuts?|range tests?|black friday|'
            r'tuning|aero kit|comes? standard|gets? AWD|replaces|designed to flex)\b')
ARTICLE_CONTENT = {
    'driventowrite.com': 'entry-content',
    'www.hagerty.com': 'article_body',
    'www.caranddriver.co.jp': 'post_body',
    'www.bmwblog.com': 'post-content',
}
KINDS = {'Meet the Designer': 'interview', 'Design Story': 'column', 'Concept': 'concept', 'Extra': 'analysis', 'News': 'news'}
FEEDS = {'': 'News', 'category/meet-the-designer-en-2': 'Meet the Designer', 'category/design-story-en': 'Design Story', 'category/newsstand': 'Design Story', 'category/concept-en': 'Concept', 'category/extra-en': 'Extra', 'category/news-en': 'News'}

def today(): return os.environ.get('DIGEST_DATE') or dt.datetime.now(ZoneInfo('Asia/Taipei')).date().isoformat()
def get(url):
    url = urllib.parse.quote(url, safe="%:/?&=+#@;,!$'()*[]")
    if urllib.parse.urlsplit(url).hostname in ('www.cardesigntv.com', 'cardesigntv.com'):
        import subprocess
        return subprocess.run(['curl', '-sfL', '-m', '15', '-A', UA['User-Agent'], url], check=True, capture_output=True, timeout=16).stdout
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=15) as r:
            if r.status != 200: raise ValueError(f'HTTP {r.status}')
            return r.read()
    except urllib.error.URLError as e:
        if 'SSL' not in str(e): raise
        import subprocess  # some hosts (carbodydesign.com) reset Python's TLS handshake; curl works
        return subprocess.run(['curl', '-sfL', '-m', '20', '-A', UA['User-Agent'], url], check=True, capture_output=True).stdout
def load(path, default):
    try: return json.loads(Path(path).read_text(encoding='utf-8'))
    except FileNotFoundError: return default

def save(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'); tmp.replace(path)

def text(value): return re.sub(r'\s+', ' ', html.unescape(re.sub('<[^>]+>', ' ', value or ''))).strip()
def migrate():
    if Q.exists(): return
    old = load(ROOT / 'data/autodesign_queue.json', {'items': {}})
    log = load(ROOT / 'data/autodesign_log.json', {'used': {}})
    used = {'ad-' + k.removeprefix('ad-'): v for k, v in log['used'].items()}
    items = {}
    for key, item in old['items'].items():
        x = dict(item); iid = 'ad-' + key.removeprefix('ad-')
        x.update(id=iid, source=AD, credit=AD, paywalled=False, kind=KINDS.get(x.get('column'), 'news'))
        x['used'] = x.get('used', False) or iid in used
        x['excerpt'] = text(x.get('excerpt'))[:600]; items[iid] = x
    save(Q, {'items': items})
    if not LOG.exists(): save(LOG, {'used': used})

class Page(HTMLParser):
    def __init__(self, raw):
        super().__init__(); self.meta = {}; self.links = []; self.scripts = []; self.times = []; self.script = None; self.feed(raw)
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'meta': self.meta[a.get('property', a.get('name', ''))] = a.get('content', '')
        if tag == 'a' and a.get('href'): self.links.append(a['href'])
        if tag == 'time' and a.get('datetime'): self.times.append(a['datetime'])
        if tag == 'script' and a.get('type') == 'application/ld+json': self.script = ''
    def handle_data(self, data):
        if self.script is not None: self.script += data
    def handle_endtag(self, tag):
        if tag == 'script' and self.script is not None:
            try: self.scripts.append(json.loads(self.script))
            except ValueError: pass
            self.script = None

class ArticleHTML(HTMLParser):
    """Collect visible paragraphs and images only within public article containers."""
    VOID = {'img', 'meta', 'link', 'br', 'hr', 'input', 'source', 'wbr', 'area', 'base', 'embed', 'param', 'track', 'col'}

    def __init__(self, raw, url, content_class=None):
        super().__init__(convert_charrefs=True)
        self.url = url; self.stack = []; self.paragraphs = []; self.images = []; self.p = None
        self.paywalled = False
        self.content_class = content_class
        self.found_content = False
        self.feed(raw); self.close()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        tokens = (a.get('class', '') + ' ' + a.get('id', '')).lower()
        if self.content_class:
            container = self.content_class in a.get('class', '').split()
            self.found_content = self.found_content or container
        else:
            container = tag in ('article', 'main') or 'entry-content' in tokens
        active = container or (self.stack[-1][1] if self.stack else False)
        blocked = (self.stack[-1][2] if self.stack else False) or tag in ('nav', 'footer', 'header', 'script', 'style', 'noscript', 'aside', 'form') or bool(re.search(r'\b(?:paywall|subscription|related|social|share|advertisement|cookie|navigation)\b', tokens)) or 'hidden' in a or a.get('aria-hidden') == 'true' or bool(re.search(r'display\s*:\s*none', a.get('style', '')))
        if tag == 'meta' and a.get('itemprop') == 'isAccessibleForFree' and a.get('content', '').lower() == 'false': self.paywalled = True
        if active and not blocked:
            if tag == 'p': self.p = []
            if tag == 'img' or (tag == 'meta' and a.get('property') == 'og:image'):
                self.add_image(a)
        if tag not in self.VOID: self.stack.append((tag, active, blocked))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID: self.handle_endtag(tag)

    def add_image(self, a):
        for dim in ('width', 'height'):
            value = a.get(dim, '').strip().removesuffix('px')
            if value.isdigit() and int(value) < 200: return
        srcset = a.get('data-srcset') or a.get('srcset', '')
        candidates = [part.strip().split() for part in srcset.split(',') if part.strip()]
        src = (candidates[-1][0] if candidates else None) or a.get('data-src') or a.get('src') or a.get('content')
        if not src: return
        src = urllib.parse.urljoin(self.url, src)
        if urllib.parse.urlsplit(src).scheme not in ('http', 'https'): return
        if re.search(r'logo|icon|\.svg(?:[?#]|$)|tracking|pixel|spacer', src, re.I): return
        if src not in self.images: self.images.append(src)

    def handle_data(self, data):
        if self.p is not None and self.stack and self.stack[-1][1] and not self.stack[-1][2]: self.p.append(data)

    def handle_endtag(self, tag):
        if tag == 'p' and self.p is not None:
            value = re.sub(r'\s+', ' ', ''.join(self.p)).strip()
            if value: self.paragraphs.append(value)
            self.p = None
        for i in range(len(self.stack)-1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]; break


def extract_article(raw, url):
    parsed = ArticleHTML(raw, url, ARTICLE_CONTENT.get(urllib.parse.urlsplit(url).hostname))
    if parsed.content_class and not parsed.found_content:
        parsed = ArticleHTML(raw, url)
    metadata = Page(raw)
    paywalled = parsed.paywalled or any(v is False or str(v).lower() == 'false' for v in values(metadata.scripts, 'isAccessibleForFree'))
    body, images = '\n\n'.join(parsed.paragraphs), parsed.images
    if len(body) < 800 and not paywalled and not parsed.found_content:
        # Lenient fallback for themes whose wrappers confuse the stack parser (Autopian, Car Body Design):
        # long <p> runs in document order, plus <figure> images, minus nav/footer/aside blocks.
        core = re.sub(r'(?is)<(nav|footer|aside|header|script|style|noscript|form)\b.*?</\1>', ' ', raw)
        paras = [text(p) for p in re.findall(r'(?is)<p\b[^>]*>(.*?)</p>', core)]
        paras = [p for p in paras if len(p) >= 60 and not re.search(r'cookie|subscribe|newsletter|all rights reserved|sign up', p, re.I)]
        if sum(map(len, paras)) > len(body):
            body = '\n\n'.join(paras)
            figs = ArticleHTML('<article>' + ' '.join(re.findall(r'(?is)<figure\b.*?</figure>', core)) + '</article>', url).images
            images = images or figs
    return body, images, paywalled


def local_links(base, links, pattern):
    origin = urllib.parse.urlsplit(base).netloc
    urls = {}
    for link in links:
        parts = urllib.parse.urlsplit(urllib.parse.urljoin(base, link))
        path = parts.path.rstrip('/')
        if parts.netloc == origin and parts.scheme == 'https' and re.fullmatch(pattern, path):
            urls[path] = parts._replace(path=path, query='', fragment='').geturl()
    return list(urls.values())


def read_article(url):
    raw = get(url).decode('utf-8', 'replace')
    parts = urllib.parse.urlsplit(url)
    if parts.hostname != 'www.autocar.jp' or not re.fullmatch(r'/post/\d+/?', parts.path):
        return extract_article(raw, url)

    post_path = parts.path.rstrip('/')
    pattern = re.escape(post_path) + r'/(?:[2-9]|[1-9]\d+)'
    pages = {1: extract_article(raw, url)}
    pending = {}
    while True:
        for link in local_links(url, Page(raw).links, pattern):
            number = int(link.rsplit('/', 1)[1])
            if number not in pages:
                pending[number] = link
        if not pending:
            break
        number = min(pending)
        link = pending.pop(number)
        raw = get(link).decode('utf-8', 'replace')
        pages[number] = extract_article(raw, link)

    paragraphs, images = {}, {}
    for body, pictures, _ in (pages[n] for n in sorted(pages)):
        paragraphs.update(dict.fromkeys(p for p in body.split('\n\n') if p))
        images.update(dict.fromkeys(pictures))
    return '\n\n'.join(paragraphs), list(images), any(result[2] for result in pages.values())


def values(obj, key):
    if isinstance(obj, dict):
        if key in obj: yield obj[key]
        for v in obj.values(): yield from values(v, key)
    elif isinstance(obj, list):
        for v in obj: yield from values(v, key)

def page(url): return Page(get(url).decode('utf-8', 'replace'))
def iso(value):
    if not value: return None
    if re.match(r'^\d{4}-\d{2}-\d{2}', str(value)): return str(value)[:10]
    return email.utils.parsedate_to_datetime(value).date().isoformat()
def item(source, prefix, url, title, date, kind, column, excerpt='', image=None, paywalled=False):
    slug = urllib.parse.urlsplit(url).path.rstrip('/').split('/')[-1]
    return dict(id=prefix + slug, source=source, credit=source, paywalled=paywalled, kind=kind, column=column,
                title_en=text(title), date=date, url=url, image=image, excerpt=text(excerpt)[:600], added=today(), used=False)

MACHINERY = r'\b(?:tractor|combine|harvester|wheel loader|excavator|farm machinery|agricultural|construction machinery|case ih|john deere|caterpillar|komatsu|jcb|fendt|kubota)\b|農機|拖拉機|收割機|工程機|裝載機|挖土機|久保田'

def machinery(value): return bool(re.search(MACHINERY, value or '', re.I))

def disegno_keep(value):
    if machinery(value): return True
    if re.search(r'car|automotive|vehicle|mobility|jaguar|transport|bmw|porsche|ferrari|volvo|polestar|renault', value, re.I): return True
    return bool(re.search(r'design studio', value, re.I) and re.search(r'mercedes|audi|bentley|rolls.royce|ford|lincoln|toyota|lexus|honda|acura|nissan|infiniti|mazda|hyundai|kia|genesis|peugeot|citro[eë]n|fiat|alfa romeo|lamborghini|maserati|aston martin|mclaren|lotus|tesla|buick|cadillac|chevrolet|gmc|rivian|lucid|volkswagen|skoda|seat|cupra|bugatti|suzuki|subaru|mitsubishi|land rover|range rover', value, re.I))

def rss_entries(url):
    return ET.fromstring(get(url)).findall('./channel/item')


def rss(url, source, prefix, label=None):
    yield from rss_items(rss_entries(url), source, prefix, label)


def rss_items(entries, source, prefix, label):
    for it in entries:
        link = (it.findtext('link') or '').strip()
        title = text(it.findtext('title')); cats = [text(c.text) for c in it.findall('category')]
        description = it.findtext('description') or ''
        body = it.findtext('{http://purl.org/rss/1.0/modules/content/}encoded') or description
        excerpt = text(body)[:600]; col = label or 'News'; kind = 'news'
        if source == AD:
            if title.upper().startswith('MEET THE DESIGNER'): col = 'Meet the Designer'
            elif col == 'News':
                for name in KINDS:
                    if name.upper() in [c.upper() for c in cats]: col = name; break
            kind = KINDS[col]
        elif label == 'Tutorial':
            kind = 'tutorial'; col = 'Design Tutorial'
            if re.search(r'webinar|course|review:|giveaway|discount', title, re.I): continue
        elif source == 'Formtrends':
            if re.search(r'\s[–-]\s.*(?:germany|uk|usa|china|japan|italy|france|sweden|remote)|\b(?:senior|junior|lead)?\s*\w*\s*designer\s*[–-]|job|vacanc|hiring', title, re.I): continue
            kind = 'interview' if re.search(r'\bon\b|interview|talks|explains', title, re.I) else 'analysis'; col = 'Formtrends'
        elif source in ('Car Design TV', 'The Autopian', 'Wallpaper*', 'Disegno'):
            if source == 'Car Design TV':
                parts = urllib.parse.urlsplit(link)
                link = urllib.parse.urlunsplit(parts._replace(query=urllib.parse.urlencode([(k,v) for k,v in urllib.parse.parse_qsl(parts.query, keep_blank_values=True) if not k.lower().startswith('utm_')])))
                kind = 'concept' if re.search(r'concept|vision', title, re.I) else 'analysis'
            else: kind = 'analysis'
            if source == 'The Autopian':
                if re.search(r'bicycle|tandem|car show', title, re.I): continue
                if not re.search(r'\b(?:design\w*|styl(?:e|ing)|sketch\w*|clay|concept\w*|proportion\w*|aerodynam\w*|bodywork)\b', title + ' ' + text(body), re.I): continue
            if source == 'Wallpaper*' and re.search(r'yacht|boat|bike|watch|review', title+' '+link, re.I): continue
            if source == 'Disegno' and not disegno_keep(title+' '+text(it.findtext('description'))+' '+link): continue
        elif source == 'designboom':
            if re.search(r'lego|auction|halloween|ghostbusters|café|cafe|gallery|gta vi|wienermobile|batmobile|illustrations?', title, re.I): continue
            if label == 'Interviews' and not re.search(r'\b(?:car|cars|automotive|vehicle|supercar|motorcycle|bike|train|tgv|railway|aircraft|aston martin|bentley|porsche|bmw|mercedes|ferrari|lamborghini|rolls-royce|volvo|polestar|lotus|toyota|honda|hyundai|kia|genesis|nissan|mazda|ford|rivian|lucid|tesla|jaguar|mclaren|bugatti|pininfarina|italdesign|giugiaro|reichman|mobility)\b', title+' '+' '.join(cats)+' '+text(body)[:500], re.I): continue
            if any(c.lower() in ('interviews', 'design interviews') for c in cats) or re.search(r'\binterview\b|\btalks?\b|\bon (?:bringing|designing|why|how)\b', title, re.I): kind = 'interview'; col = 'Designer Interview'
            elif re.search(r'sketch|clay model|days from sketch|design process|drawing', title+' '+excerpt, re.I): kind = 'making_of'; col = 'Making-of'
            elif any(c.lower() == 'car concept' for c in cats): kind = 'concept'; col = 'Concept'
            else: kind = 'analysis'; col = 'Design Feature'
        elif source == 'Dezeen':
            kind = 'interview' if re.search(r'\binterview\b|["“][^"”]{8,}["”]\s*(?:says|said|explains|according)', title+' '+excerpt, re.I) else ('concept' if 'concept' in (title+' '+excerpt).lower() else 'news')
            col = kind.title()
        elif source in (DTW, HAG, CJ, BB):
            tags = ' '.join(cats)
            if source == CJ:
                search = title + ' ' + tags
                if not re.search(DESIGN_JA, search) or not re.search(CJ_DESIGN_TITLE, title):
                    continue
                if re.search(r'占い|トミカ|用品|パーツ|\b(?:accessories|parts)\b', search, re.I):
                    continue
                excerpt = text(description) or excerpt
                kind = 'interview' if re.search(r'デザイナー|インタビュー|語る', search + ' ' + excerpt) else 'analysis'
            elif source == BB:
                if re.search(BMW_NEWS, title, re.I):
                    continue
                # The editorial slug sometimes names a design history that the display title omits.
                if not re.search(DESIGN_EN, title + ' ' + tags, re.I) and 'design-history' not in urllib.parse.urlsplit(link).path:
                    continue
                kind = 'analysis'
            else:
                kind = 'interview' if source == HAG and re.search(r'\binterview\b', title + ' ' + tags, re.I) else 'analysis'
            col = 'Designer Interview' if kind == 'interview' else 'Design Story'
        else:
            design = re.search(r'sketch|design|making', title, re.I)
            if 'Production Cars' in cats and not design: continue
            kind = 'making_of' if design else ('concept' if 'Concept Cars' in cats else 'news')
            col = 'Making-of' if kind == 'making_of' else kind.title()
        image = re.search(r'<img[^>]+src=[\'"]([^\'"]+)', body)
        row = item(source, prefix, link, title, iso(it.findtext('pubDate')), kind, col, excerpt, html.unescape(image[1]) if image else None)
        if source == CJ: row['language'] = 'ja'
        if source in (DTW, BB): row['grade'] = 'fallback'
        yield row


def recent_rss(url, source, prefix, cutoff):
    seen = set()
    for number in itertools.count(1):
        entries = rss_entries(url if number == 1 else f'{url}?paged={number}')
        links = {entry.findtext('link') for entry in entries}
        if not links - seen:
            break
        seen.update(links)
        yield from rss_items(entries, source, prefix, None)
        dates = [iso(entry.findtext('pubDate')) for entry in entries if entry.findtext('pubDate')]
        if dates and min(dates) < cutoff:
            break

# 02: specific vehicles and lower-priority agricultural/construction machinery; design craft, not launch news.
CRAFT = {
  '設計故事': r'design story|story behind|development story|before production|from concept to production|inspired by|inspiration|wanted (?:it )?to (?:feel|look|express)|feeling of|emotion|design theme|theme was|concept was|we didn.t want|開発ストーリー|開発秘話|コンセプトは|イメージ|狙い|ispirazion',
  '設計師專訪': r'designer|head of design|design director|chief designer|told us|explains|interview|デザイナー|インタビュー|語る',
  '草圖與流程': r'sketch|render|drawing|tape drawing|clay|scale model|full.size model|mock.?up|design process|design review|iteration|competition between|theme selection|digital model|\bVR\b|alias|スケッチ|レンダリング|クレイ|モデル化|デザインプロセス|schizz|modello',
  '造型手法': r'proportion|surfac|feature line|character line|shoulder|beltline|stance|\bDLO\b|daylight opening|graphic|silhouette|overhang|tumblehome|plan view|volume|sculpt|form language|design language|fuel tank shape|tank shape|tail section|cowl|fairing|プロポーション|面構成|キャラクターライン|造形|スタンス|フォルム|シルエット|proporzion|superfic',
  '人因工程': r'ergonom|packag|h.point|hip point|seating position|riding position|visibility|sightline|ingress|egress|step.in|headroom|legroom|reach|human factor|interior layout|cabin layout|usability|パッケージ|居住性|視界|乗降|人間工学|ポジション|abitabil',
  '空力與工程': r'aerodynam|\bcd\b|drag coefficient|downforce|wind tunnel|airflow|cooling|cfd|lightweight|stiffness|engineering challenge|solved|trade.off|regulation|crash|空力|風洞|空気抵抗|冷却|剛性|aerodinam',
}
NEWS = r'\bprice[ds]?\b|\$\d|€\d|£\d|\bMSRP\b|on sale|launch(?:es|ed)? in|deliveries|\brange of\b|\bkWh\b|horsepower|\bhp\b|\bkW\b|0.(?:60|100)|torque|top speed|order books|trim levels?|lease|価格|発売|万円|prezzo'
def craft_scores(t):
    t=t or ''
    return {k: len(set(m.lower() for m in re.findall(v, t, re.I))) for k,v in CRAFT.items()}
def news_score(t): return len(re.findall(NEWS, t or '', re.I))
def craft_score(t):
    c=craft_scores(t); return sum(v for k,v in c.items() if k!='設計師專訪')+min(c['設計師專訪'],2)
    # 設計師專訪 alone is not craft; it only adds weight to real design discussion
def design_tag(t):
    c=craft_scores(t); c['設計師專訪']=min(c['設計師專訪'],2)
    return max(c, key=c.get) if any(c.values()) else ''
def craft_ok(x, body):
    # Full-body test: enough distinct craft terms and not dominated by spec/price/launch talk.
    if re.search(r'人事|就任|任命|退任|顔ぶれが交代|appointed|joins as|steps down|auto show', x.get('title_en', ''), re.I): return False
    c=craft_score(body); n=news_score(body)
    if x.get('kind')=='issue_sample': return c>=2 and n<=c
    # zley 11/4 bar (ADP Capri interview type): Auto&Design pages must tell the design story —
    # process, sketches, intent, designer voice — not just present a product.
    if x.get('source')==AD:
        k=craft_scores(body); story=k['設計故事']+k['草圖與流程']+min(k['設計師專訪'],2)
        if story<3: return False
    if x.get('kind')=='tutorial': return c>=2
    return c>=4 and n<c

MF = 'CAR STYLING / Motor-Fan'
ADP = 'Automotive Design Planet'
HD = 'Honda Design'

def core77_title(title): return re.sub(r'\s+- Core77$', '', title).strip()
def core77_keep(title):
    return bool(machinery(title) or re.search(r'car|auto|vehicle|\bEV\b|concept|dashboard|cockpit|seat|truck|SUV|pillar|aerodynamic|design', title, re.I)) and not re.search(r'bicycle|\bbike\b|lamp|desk', title, re.I)

def public_article(source, prefix, url):
    p = page(url); title = p.meta.get('og:title', '')
    date = iso(next(values(p.scripts, 'datePublished'), None) or p.meta.get('article:published_time') or p.meta.get('datePublished') or p.meta.get('date'))
    if source == MF:
        title = title.removesuffix(' | Motor Fan｜自動車情報のモーターファン')
        kind = 'concept' if 'コンセプト' in title else ('interview' if re.search(r'インタビュー|語る|デザイナー', title) else ('analysis' if re.search(r'スタイリング|インテリア|CMF|デザイン|解説|編', title) else 'news'))
        column = 'CAR STYLING'
    elif source == 'Motor-Fan TECH':
        title = title.removesuffix(' | Motor Fan｜自動車情報のモーターファン'); kind = 'analysis'; column = 'Motor-Fan TECH'
    elif source == ADP:
        m = re.search(r'/stories/(\d{10})-', url)
        if m and not date: date = dt.datetime.fromtimestamp(int(m[1]), dt.timezone.utc).date().isoformat()
        kind = 'interview' if re.search(r'interview', url + title, re.I) else 'analysis'; column = 'Design Story'
        # Full text is for signed-in members; scripts never log in. The routine's browser subagent reads it.
    else:
        if not date:
            match = re.search(r'(?<!\d)(20\d{2})(0[1-9]|1[0-2])', urllib.parse.urlsplit(url).path)
            if match: date = f'{match[1]}-{match[2]}-01'
        kind = 'interview'; column = 'Honda Design Interview'
    x = item(source, prefix, url, title, date, kind, column, p.meta.get('og:description', ''), p.meta.get('og:image'))
    if source in (MF, 'Motor-Fan TECH'): x['language'] = 'ja'
    if source == ADP: x['needs_browser'] = True
    return x


def autocar_japan_listing(raw, url):
    cards = re.findall(
        r'<h2\b[^>]*>\s*<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>\s*</h2>'
        r'\s*<div class="list-meta">\s*<p class="date">(.*?)</p>\s*<p>(.*?)</p>',
        raw, re.S | re.I)
    for link, heading, stamp, excerpt in cards:
        links = local_links(url, [link], r'/post/\d+')
        date = re.search(r'\d{4}\.\d{2}\.\d{2}', text(stamp))
        if links and date:
            yield links[0], text(heading), date[0].replace('.', '-'), excerpt


def autocar_japan(cutoff):
    pending = [AJ_SERIES]
    seen = set(pending)
    while pending:
        url = pending.pop(0)
        raw = get(url).decode('utf-8', 'replace')
        cards = list(autocar_japan_listing(raw, url))
        for link, title, date, excerpt in cards:
            if re.search(r'デザイナー|デザイン|キーマンたちが語る', title):
                row = item(AJ, 'aj-', link, title, date, 'interview', 'Designer Interview', excerpt)
                row['language'] = 'ja'
                yield row
        if not cards or min(card[2] for card in cards) < cutoff:
            break
        for link in local_links(url, Page(raw).links, r'/series/column21/page/\d+'):
            if link not in seen:
                seen.add(link)
                pending.append(link)


def publication_date(p):
    return iso(p.meta.get('article:published_time') or next(values(p.scripts, 'datePublished'), None)
               or p.meta.get('datePublished') or next(iter(p.times), None))


def renault_group():
    links = local_links(RG_LISTING, page(RG_LISTING).links, r'/en/magazine/[^?#]*from-vision-to-road[^/]*')
    for link in links:
        url = link + '/'
        try:
            p = page(url)
            yield item(RG, 'rg-', url, p.meta.get('og:title', ''), publication_date(p),
                       'analysis', 'From vision to road', p.meta.get('og:description'), p.meta.get('og:image'))
        except Exception as e:
            print(f'{RG} {url}: {e}', file=sys.stderr)


def document_title(raw):
    match = re.search(r'<title\b[^>]*>(.*?)</title>', raw, re.S | re.I)
    return text(match[1]) if match else ''


def christophorus(cutoff):
    links = local_links(CH_HOME, page(CH_HOME).links, r'/en/20\d\d/\d+/[^/]+\.html')
    issues = {}
    for url in links:
        issue_url = url.rsplit('/', 1)[0] + '.html'
        year = urllib.parse.urlsplit(url).path.split('/')[2]
        if year >= cutoff[:4]:
            issues.setdefault(issue_url, []).append(url)
    for issue_url, urls in issues.items():
        try:
            issue = get(issue_url).decode('utf-8', 'replace')
        except Exception as e:
            print(f'{CH} {issue_url}: {e}', file=sys.stderr)
            issue = ''
        # The issue label is a quarter and year, for example 04/2026.
        # Use the first day of the quarter's last month as an estimated date.
        match = re.match(r'0([1-4])/(20\d\d)\b', document_title(issue))
        estimate = f'{match[2]}-{int(match[1]) * 3:02d}-01' if match else None
        if estimate and estimate < cutoff:
            continue
        urls = list(dict.fromkeys(urls + local_links(CH_HOME, Page(issue).links,
                                                     re.escape(urllib.parse.urlsplit(issue_url).path.removesuffix('.html')) + r'/[^/]+\.html')))
        for url in urls:
            try:
                raw = get(url).decode('utf-8', 'replace')
                p = Page(raw)
                title = p.meta.get('og:title') or document_title(raw).removesuffix(' | Porsche Christophorus')
                paragraphs = ArticleHTML(raw, url).paragraphs
                excerpt = ' '.join(paragraphs[:1]) or p.meta.get('description', '')
                if not re.search(DESIGN_EN + r'|\b(?:styling|coachbuilding|bodywork)\b',
                                 title + ' ' + excerpt, re.I):
                    continue
                date = publication_date(p)
                row = item(CH, 'ch-', url, title, date or estimate, 'analysis', 'Design Story',
                           excerpt, urllib.parse.urljoin(url, p.meta.get('og:image', '')) if p.meta.get('og:image') else None)
                if not date and estimate: row['date_estimated'] = True
                yield row
            except Exception as e:
                print(f'{CH} {url}: {e}', file=sys.stderr)


def weekly_due(last_checked, date):
    return not last_checked or (date - dt.date.fromisoformat(last_checked)).days >= 7


def fetch(days, force_weekly=False):
    migrate(); q = load(Q, {'items': {}})
    date = dt.date.fromisoformat(today())
    cut = (date - dt.timedelta(days=days)).isoformat()
    weekly_cut = (date - dt.timedelta(days=max(days, 90))).isoformat()
    count = 0
    for x in q['items'].values():
        if x['source'] == 'Core77':
            x['title_en'] = core77_title(x['title_en'])
            if not core77_keep(x['title_en']): x['removed'] = True
    def add(x, cutoff=cut):
        nonlocal count
        if not x['date'] or (x['date'] < cutoff and x['kind'] != 'tutorial' and x['source'] != ADP) or (x['kind'] == 'news' and x['source'] != AD): return
        old = q['items'].get(x['id'])
        if old:
            if x['source'] == AD and list(KINDS).index(x['column']) < list(KINDS).index(old['column']): old.update(column=x['column'], kind=x['kind'])
        else: q['items'][x['id']] = x; count += 1

    daily_jobs = [
        (DTW, lambda: recent_rss('https://driventowrite.com/category/car-styling-and-design/feed/', DTW, 'dtw-', cut)),
        (HAG, lambda: rss('https://www.hagerty.com/media/category/design/feed/', HAG, 'hag-')),
        (CJ, lambda: recent_rss('https://www.caranddriver.co.jp/feed/', CJ, 'cj-', cut)),
        (AJ, lambda: autocar_japan(cut)),
    ]
    weekly_jobs = [
        (RG, renault_group),
        (CH, lambda: christophorus(weekly_cut)),
        (BB, lambda: recent_rss('https://www.bmwblog.com/feed/', BB, 'bb-', weekly_cut)),
    ]

    def fetch_source(source, articles, cutoff):
        try:
            for x in articles():
                add(x, cutoff)
        except Exception as e:
            print(f'{source}: {e}', file=sys.stderr)

    for source, articles in daily_jobs:
        fetch_source(source, articles, cut)
    state = load(WEEKLY_STATE, {})
    checked = dict(state)
    for source, articles in weekly_jobs:
        if force_weekly or weekly_due(state.get(source), date):
            fetch_source(source, articles, weekly_cut)
            checked[source] = date.isoformat()
    jobs = [(AD, f'https://autodesignmagazine.com/en/{path+"/" if path else ""}feed/', 'ad-', col) for path,col in FEEDS.items()]
    jobs += [('Dezeen','https://www.dezeen.com/tag/cars/feed/','dz-',None), ('Car Body Design','https://www.carbodydesign.com/feed/','cbd-',None)]
    jobs += [('designboom','https://www.designboom.com/tag/car-design/feed/','db-','Car Design'), ('designboom','https://www.designboom.com/category/interviews/feed/','db-','Interviews')]
    jobs += [('Car Design TV', 'https://www.cardesigntv.com/feed/', 'cdtv-', 'Design Analysis'),
             ('The Autopian', 'https://www.theautopian.com/feed/', 'ap-', 'Design stories'),
             ('Wallpaper*', 'https://www.wallpaper.com/feeds/tag/transportation', 'wp-', 'Transportation'),
             ('Disegno', 'https://disegnojournal.com/newsfeed?format=rss', 'dg-', 'Disegno'),
             ('Formtrends', 'https://www.formtrends.com/feed/', 'ft-', 'Formtrends')]
    cdtv = [job for job in jobs if job[0] == 'Car Design TV']
    jobs = [job for job in jobs if job[0] != 'Car Design TV']
    def fetch_feed(source, url, prefix, label):
        for p in range(1, 6 if source == AD else (4 if label == 'Tutorial' else 2)):
            try:
                batch = list(rss(url + (f'?paged={p}' if p > 1 else ''), source, prefix, label))
                for x in batch: add(x)
                if not batch or (label != 'Tutorial' and min(x['date'] for x in batch if x['date']) < cut) or len(batch) < 10: break
            except Exception as e:
                timeout = isinstance(e, (TimeoutError, subprocess.TimeoutExpired)) or (isinstance(e, subprocess.CalledProcessError) and e.returncode == 28)
                message = 'timeout' if timeout else str(e)
                print(f'{source}: {message}, skipped' if source == 'Car Design TV' else f'{source}: {e}', file=sys.stderr); break
    for job in jobs: fetch_feed(*job)
    for source, base, pattern, prefix, limit in [
        ('Car Design News','https://www.cardesignnews.com/',r'/(?:cars|cmf|designers|interiors|lighting|ux)/[^/?#]+/\d+/?$', 'cdn-',25),
        ('Core77','https://www.core77.com/transportation',r'/posts/\d+/[^/?#]+/?$', 'c77-',25)]:
        try: links = list(dict.fromkeys(urllib.parse.urljoin(base, urllib.parse.urlsplit(u).path) for u in page(base).links if re.search(pattern, urllib.parse.urlsplit(u).path) and urllib.parse.urlsplit(urllib.parse.urljoin(base,u)).netloc == urllib.parse.urlsplit(base).netloc))
        except Exception as e: print(f'{source}: {e}', file=sys.stderr); continue
        new = 0
        for url in links:
            if any(x['url'].rstrip('/') == url.rstrip('/') for x in q['items'].values()): continue
            if new >= limit: break
            new += 1
            try:
                p = page(url); title = p.meta.get('og:title',''); slug = urllib.parse.urlsplit(url).path
                if source == 'Car Design News' and re.search(r'joins|appointed|to-lead|retires|passed-away', slug+' '+title, re.I): continue
                if source == 'Core77':
                    title = core77_title(title)
                    if not core77_keep(title): continue
                date = iso(p.meta.get('article:published_time') or next(values(p.scripts,'datePublished'), None) or next(iter(p.times), None))
                if not date: continue
                kind = 'interview' if source == 'Car Design News' and re.search(r'/designers/|on-|vp-|head-of-design|talks', slug+' '+title, re.I) else 'analysis'
                free = next(values(p.scripts,'isAccessibleForFree'), True)
                add(item(source,prefix,url,title,date,kind,kind.title(),p.meta.get('og:description') or p.meta.get('description',''),p.meta.get('og:image'),free is False or str(free).lower() == 'false'))
            except Exception as e: print(f'{source} {url}: {e}', file=sys.stderr)
    for source, base, pattern, prefix, limit in [
        (MF, 'https://motor-fan.jp/publisher/carstyling-jp/', r'^/article/\d+/?$', 'mf-', 15),
        (MF, 'https://motor-fan.jp/publisher/carstyling-jp/page/2/', r'^/article/\d+/?$', 'mf-', 15),
        ('Motor-Fan TECH', 'https://motor-fan.jp/publisher/tech/', r'^/article/\d+/?$', 'mft-', 10),
        (ADP, 'https://automotivedesignplanet.com/', r'^/stories/\d{10}-', 'adp-', 15),
        (HD, 'https://global.honda/jp/design/', r'/design/interview/', 'hd-', None)]:
        try:
            links = list(dict.fromkeys(urllib.parse.urljoin(base, urllib.parse.urlsplit(u).path) for u in page(base).links if re.search(pattern, urllib.parse.urlsplit(u).path) and urllib.parse.urlsplit(urllib.parse.urljoin(base,u)).netloc == urllib.parse.urlsplit(base).netloc))
        except Exception as e: print(f'{source}: {e}', file=sys.stderr); continue
        new = [url for url in links if not any(x['url'].rstrip('/') == url.rstrip('/') for x in q['items'].values())]
        for url in new[:limit]:
            try: add(public_article(source, prefix, url))
            except Exception as e: print(f'{source} {url}: {e}', file=sys.stderr)
    for job in cdtv: fetch_feed(*job)
    save(Q,q)
    if checked != state:
        save(WEEKLY_STATE, checked)
    return count

def expired(x,date):
    # zley: back-issue sample cards only while the issue is within 12 months of release.
    if x.get('kind')!='issue_sample' or not x.get('back_issue') or not x.get('release_date'): return False
    d=dt.date.fromisoformat(date); r=dt.date.fromisoformat(x['release_date'][:10])
    try: cutoff=d.replace(year=d.year-1)
    except ValueError: cutoff=d.replace(year=d.year-1,day=28)
    return r<cutoff

def tier(x):
    s,k=x['source'],x['kind']
    if s == 'Car Design News': return 98
    if k == 'issue_sample': return 0 if not x.get('back_issue') else 3
    return {
        (AD, 'interview'): 1, (AD, 'column'): 1,
        (MF, 'analysis'): 2,
        (MF, 'interview'): 2, (HD, 'interview'): 2,
        ('designboom', 'interview'): 2, ('designboom', 'making_of'): 2, ('designboom', 'analysis'): 4, ('designboom', 'concept'): 5,
        (AD, 'concept'): 4, (AD, 'analysis'): 4,
        ('The Autopian', 'analysis'): 3, ('Car Design TV', 'analysis'): 3,
        ('Car Body Design', 'tutorial'): 3, ('Formtrends', 'interview'): 3, ('Formtrends', 'analysis'): 5,
        (ADP, 'interview'): 1, (ADP, 'analysis'): 2, ('Motor-Fan TECH', 'analysis'): 4,
        (CJ, 'interview'): 3, (CJ, 'analysis'): 3, (AJ, 'interview'): 3,
        (RG, 'analysis'): 3, (CH, 'analysis'): 4, (HAG, 'analysis'): 4, (HAG, 'interview'): 4,
        (DTW, 'analysis'): 6, (BB, 'analysis'): 6,
        ('Car Body Design', 'making_of'): 5, ('Car Body Design', 'concept'): 5,
        ('Car Design TV', 'concept'): 5, (MF, 'concept'): 5,
        ('Dezeen', 'interview'): 6, ('Dezeen', 'concept'): 6,
        ('Wallpaper*', 'analysis'): 6, ('Disegno', 'analysis'): 6,
        (AD, 'news'): 7, ('Core77', 'analysis'): 8,
    }.get((s,k),99)


def select(items, used, date, n=None, exclude=''):
    ex = [s.strip().lower() for s in (exclude or '').split(',') if s.strip()]
    pool = [x for x in items if not x.get('removed') and not x.get('used') and x['id'] not in used and x['date'] <= date and not any(k in (x['title_en']+' '+x.get('excerpt','')).lower() for k in ex) and (x['kind'] != 'issue_sample' or x.get('due',x['date']) <= date) and tier(x)<99 and not expired(x,date)]
    if n is None:
        start = (dt.date.fromisoformat(date)-dt.timedelta(days=7)).isoformat()
        fresh = [x for x in pool if start <= x['date'] <= date]
        batches = collections.Counter(x['date'] for x in fresh if x['source']==AD and x['column']=='Design Story')
        n = 2 if any((x['source']==AD and x['column']=='Meet the Designer') for x in fresh) or any(v>=3 for v in batches.values()) or any(x['kind']=='issue_sample' and x.get('due')==date for x in pool) else 1
    sample_used = any(x['kind']=='issue_sample' and used.get(x['id'])==date for x in items)
    if sample_used: pool = [x for x in pool if x['kind'] != 'issue_sample']
    def hint(x):
        if x.get('craft') is not None: return 0 if x.get('craft_ok') else 3  # from rescore --fetch
        t=x['title_en']+' '+x.get('excerpt',''); c=craft_score(t); n=news_score(t)
        return -1 if c>=3 else (2 if n>c else 0)
    pool=[x for x in pool if x.get('craft_ok') is not False]
    # zley: diversify. A source used yesterday sorts after other qualifying sources of the same rank.
    byid={y['id']:y for y in items}; prev=(dt.date.fromisoformat(date)-dt.timedelta(days=1)).isoformat()
    yesterday={byid[i]['source'] for i,d in used.items() if d==prev and i in byid}
    pool.sort(key=lambda x:(x.get('grade') == 'fallback',machinery(x['title_en']+' '+x.get('excerpt','')),tier(x)+(0 if tier(x)==0 else hint(x)),x['source'] in yesterday,x.get('due',x['date']),x['id']))
    result = []
    ad_used = any(used.get(x['id'])==date and x['source']==AD for x in items)
    for x in pool:
        if len(result)>=n: break
        if x['kind']=='issue_sample':
            if sample_used: continue
            sample_used=True
        if x['source']=='Core77' and any(y['source']!='Core77' for y in pool): continue
        # zley pacing: every source (ADP, Auto&Design incl. issue samples, …) max 1 card per day.
        today_src={byid[i]['source'] for i,d in used.items() if d==date and i in byid}|{y['source'] for y in result}
        if x['source'] in today_src: continue
        # zley pacing: Auto&Design (issue samples + web columns combined) max 1 card per day.
        if x['source']==AD:
            if ad_used: continue
            ad_used=True
        result.append(x)
    return result

def pick(date,n,exclude,imgdir,dry_run=False):
    migrate(); q=load(Q,{'items':{}}); used=load(LOG,{'used':{}})['used']; out=[]
    candidates=list(q['items'].values())
    cache_root=Path(os.environ.get('ADP_CACHE_DIR','/workspace/ai-digest/source_cache/adp')).expanduser().resolve()
    cached=load(cache_root / 'cache.json', {'entries': []}).get('entries', [])
    target=n if n is not None else len(select(candidates,used,date,None,exclude))
    # Re-select after rejection so a short teaser never consumes a daily slot.
    while len(out) < target:
        batch=select(candidates,used,date,1,exclude)
        if not batch: break
        x=batch[0]; candidates=[y for y in candidates if y['id'] != x['id']]
        body=''; images=[]; reason=None; cache_entry=None
        if x.get('needs_browser') or x.get('source') == ADP:
            cache_entry=next((e for e in cached if e.get('status') == 'pending' and (e.get('id') == x['id'] or e.get('url') == x.get('url')) and isinstance(e.get('full_text'), str) and e['full_text'].strip()), None)
            if not cache_entry: continue
            body=cache_entry['full_text']
        elif x.get('paywalled') or x['source']=='Car Design News':
            x['paywalled']=True; reason='paywalled'
        elif x['kind']=='issue_sample':
            body=x.get('notes',''); 
            if not (x.get('crops') or x.get('crop1')): reason='no_crops'
            elif len(body)<200: reason='no_notes'
        else:
            try:
                body,images,paywalled=read_article(x['url'])
                if x.get('needs_browser'): pass  # partial public text is fine; browser fills the rest
                elif paywalled: x['paywalled']=True; reason='paywalled'
                elif len(body)<800: reason='body_too_short'
            except Exception as e:
                reason='fetch_failed'
                print(f"article {x['id']}: {e}",file=sys.stderr)
        if not reason and not x.get('needs_browser') and not craft_ok(x, body+' '+x['title_en']): reason='not_design_craft'
        if reason:
            if reason=='not_design_craft': x['craft_ok']=False
            x['skipped_reason']=reason
            continue
        x.pop('skipped_reason',None)
        candidates=[y for y in candidates if y['source']!=x['source']]  # 1 per source per day
        o={k:x.get(k) for k in ('id','source','credit','kind','column','date','url','paywalled','excerpt','needs_browser')}
        o.update({k: x[k] for k in ('grade', 'language', 'date_estimated') if k in x})
        o.update(orig=x['title_en'],title='',browser_task=None,design_tag=design_tag(body+' '+x['title_en']),points=[],craft_score=craft_score(body),body=body if cache_entry else body[:12000],images=images,image=None,image2=None,more_images=[])
        if cache_entry: o['from_cache']=True
        if x['kind']=='issue_sample':
            o.update({k:x.get(k) for k in ('issue_no','part','sample_pages','section','language')})
            candidates=[y for y in candidates if y['kind']!='issue_sample']
        if imgdir:
            Path(imgdir).mkdir(parents=True,exist_ok=True)
            sources=cache_entry.get('images', []) if cache_entry else ((x.get('crops') or [x.get('crop1'),x.get('crop2')]) if x['kind']=='issue_sample' else images)
            downloaded=[]
            for src in sources:
                if not src: continue
                if len(downloaded)>=3: break
                try:
                    if cache_entry:
                        path=(cache_root / src['file']).resolve()
                        if cache_root not in path.parents: raise ValueError('image path is outside cache')
                        name=path.name; shutil.copyfile(path, Path(imgdir)/name)
                        downloaded.append(dict(file=name, alt=src.get('alt') or x['title_en'], credit=src.get('credit') or 'via Automotive Design Planet', credit_url=src.get('credit_url') or x['url']))
                        continue
                    if x['kind']=='issue_sample':
                        ext=Path(src).suffix; data=Path(src).read_bytes(); credit=f"Auto&Design No.{x['issue_no']}, via OverDrive sample"; credit_url=x['overdrive_url']
                    else:
                        ext=Path(urllib.parse.urlsplit(src).path).suffix.lower(); data=get(src); credit=x['credit']; credit_url=x['url']
                    if ext.lower() not in ('.jpg','.jpeg','.png','.webp','.gif'): ext='.jpg'
                    slot=len(downloaded)+1
                    name=x['id'][:50]+(f'-{slot}' if slot>1 else '')+ext
                    (Path(imgdir)/name).write_bytes(data)
                    downloaded.append(dict(file=name,alt=x['title_en'],credit=credit,credit_url=credit_url))
                except Exception as e: print(f"image {x['id']}: {e}",file=sys.stderr)
            if downloaded: o['image']=downloaded[0]
            if len(downloaded)>1: o['image2']=downloaded[1]
            o['more_images']=downloaded[2:]
        out.append(o)
    if not dry_run: save(Q,q)
    for o in out:
        if not re.fullmatch(r"[\x00-\u024f’‘“”–—…· ]*", o.get('orig') or ''):
            print(f"NOTE {o['id']}: orig title is not English; build.py hides it (add orig_title_zh only for a needed term with 中文註解). Write title/summary in 繁中, no kana.", file=sys.stderr)
    print(json.dumps(out,ensure_ascii=False,indent=2))

def rescore(fetch_body=False, limit=None):
    migrate(); q=load(Q,{'items':{}}); used=load(LOG,{'used':{}})['used']; d=today(); n=0
    live=[x for x in q['items'].values() if not x.get('removed') and not x.get('used') and x['id'] not in used and tier(x)<99 and not expired(x,d) and not x.get('paywalled') and x['source']!='Car Design News']
    for x in live:
        if fetch_body and (limit is None or n<limit) and x.get('craft') is None:
            n+=1
            try:
                if x['kind']=='issue_sample': body=x.get('notes','')
                else:
                    body, _, paywalled = read_article(x['url'])
                    if paywalled: x['paywalled']=True; x['skipped_reason']='paywalled'; continue
                if x['kind']!='issue_sample' and len(body)<800 and not x.get('needs_browser'): x['craft_ok']=False; x['craft']=0; x['skipped_reason']='body_too_short'; continue
                if x.get('needs_browser'): x['craft']=craft_score(body+' '+x['title_en']); x['craft_ok']=True; x['design_tag']=design_tag(body+' '+x['title_en']); continue
                x['craft']=craft_score(body+' '+x['title_en']); x['craft_news']=news_score(body); x['craft_ok']=craft_ok(x, body+' '+x['title_en']); x['design_tag']=design_tag(body+' '+x['title_en'])
            except Exception as e: print(f"rescore {x['id']}: {e}",file=sys.stderr)
    save(Q,q)
    ok=[x for x in live if x.get('craft_ok')]
    print(json.dumps(dict(live=len(live),checked=sum(1 for x in live if x.get('craft') is not None),qualify=len(ok),by_source=dict(collections.Counter(x['source'] for x in ok)),by_tag=dict(collections.Counter(x.get('design_tag') for x in ok))),ensure_ascii=False))

def commit(date,ids):
    migrate(); q=load(Q,{'items':{}}); log=load(LOG,{'used':{}})
    for iid in ids:
        matches=[k for k in q['items'] if k==iid or k[:53]==iid or ('ad-'+k.removeprefix('ad-')[:50])==iid]
        if len(matches)!=1: raise ValueError(f'Unknown or ambiguous id: {iid}')
        key=matches[0]; log['used'][key]=date; q['items'][key]['used']=True
    save(LOG,log); save(Q,q); print('logged',ids)

def status():
    migrate(); q=load(Q,{'items':{}}); used=load(LOG,{'used':{}})['used']
    left=[x for x in q['items'].values() if not x.get('removed') and not x.get('used') and x['id'] not in used]
    print(json.dumps(dict(unused=len(left),by_source=dict(collections.Counter(x['source'] for x in left)),by_kind=dict(collections.Counter(x['kind'] for x in left)),used=len(used),weeks_at_1_per_day=round(len(left)/7,1)),ensure_ascii=False))

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('cmd',choices=['fetch','pick','commit','status','rescore']); ap.add_argument('--date'); ap.add_argument('--days',type=int,default=14); ap.add_argument('--n',type=int); ap.add_argument('--exclude',default=''); ap.add_argument('--img-dir'); ap.add_argument('--ids',default=''); ap.add_argument('--fetch-body',action='store_true'); ap.add_argument('--limit',type=int)
    ap.add_argument('--dry-run',action='store_true',help='do not persist queue changes (pick still fetches public HTML)')
    ap.add_argument('--weekly', action='store_true', help='check weekly sources even if already checked this week')
    a=ap.parse_args()
    if a.cmd in ('pick','commit'):
        if not a.date: ap.error('--date is required')
        dt.date.fromisoformat(a.date)
    if a.cmd == 'commit' and not a.ids.strip(): ap.error('--ids is required')
    if a.n is not None and a.n<1: ap.error('--n must be positive')
    if a.cmd=='fetch': print('new',fetch(a.days,a.weekly)); status()
    elif a.cmd=='pick': pick(a.date,a.n,a.exclude,a.img_dir,a.dry_run)
    elif a.cmd=='commit': commit(a.date,[x.strip() for x in a.ids.split(',') if x.strip()])
    elif a.cmd=='rescore': rescore(a.fetch_body,a.limit)
    else: status()

if __name__=='__main__': main()
