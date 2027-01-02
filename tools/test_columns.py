"""Offline regressions for selection, migration, public teasers, and sample preparation."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import columns as c
import od_sample as od


def entry(iid, source=c.AD, kind='column', date='2026-11-01', **extra):
    x = c.item(source, '', 'https://example.com/' + iid, iid, date, kind,
               {'column': 'Design Story', 'interview': 'Meet the Designer'}.get(kind, kind.title()))
    x.update(extra)
    return x


class SelectionTests(unittest.TestCase):
    def test_tiers_oldest_first_and_core77_fallback(self):
        items = [entry('core', 'Core77', 'analysis', '2026-01-01'),
                 entry('cdn', 'Car Design News', 'interview'),
                 entry('new'), entry('old', date='2026-10-01')]
        self.assertEqual([x['id'] for x in c.select(items, {}, '2026-11-04', 8)], ['old', 'cdn'])  # A&D max 1/day
        self.assertEqual(c.select(items, {'old': 'D', 'new': 'D', 'cdn': 'D'}, '2026-11-04')[0]['id'], 'core')

    def test_samples_due_one_per_day_and_second_is_column(self):
        items = [entry('sample1', kind='issue_sample', due='2026-11-04'),
                 entry('sample2', kind='issue_sample', due='2026-11-04'),
                 entry('future', kind='issue_sample', due='2026-11-07'), entry('column'), entry('tv', 'Car Design TV', 'analysis')]
        self.assertEqual([x['id'] for x in c.select(items, {}, '2026-11-04')], ['sample1', 'tv'])
        self.assertEqual([x['id'] for x in c.select(items, {'sample1': '2026-11-04'}, '2026-11-04', 3)], ['tv'])

    def test_core77_fallback_after_daily_sample_already_used(self):
        items = [entry('used-sample', kind='issue_sample'), entry('due-sample', kind='issue_sample'),
                 entry('core', 'Core77', 'analysis')]
        self.assertEqual([x['id'] for x in c.select(items, {'used-sample': '2026-11-04'}, '2026-11-04', 2)], ['core'])

    def test_orig_line_hides_non_english(self):
        import importlib.util, os
        sp = importlib.util.spec_from_file_location('b', os.path.join(os.path.dirname(__file__), 'build.py'))
        b = importlib.util.module_from_spec(sp); sp.loader.exec_module(b)
        self.assertIn('Quadricycle Planet', b.orig_line({'orig': 'Quadricycle Planet (Design trends)'}))
        self.assertEqual(b.orig_line({'orig': '部品点数を抑えた合理的なデザイン'}), '')
        self.assertEqual(b.orig_line({'orig': 'Pianeta quadriciclo: è più piccolo'}), '')
        g = b.zh_alts({'title': '第二代 Dacia Spring', 'image': {'alt': 'ダチア・スプリング'}, 'more_images': [{'alt': 'Dacia Spring rear'}, {'alt': '部品点数を抑えた'}]})
        self.assertEqual(g['image']['alt'], '第二代 Dacia Spring 圖 1')
        self.assertEqual(g['more_images'][0]['alt'], 'Dacia Spring rear')
        self.assertEqual(g['more_images'][1]['alt'], '第二代 Dacia Spring 圖 3')

    def test_ad_body_points_and_fallback(self):
        import importlib.util, os
        sp = importlib.util.spec_from_file_location('b', os.path.join(os.path.dirname(__file__), 'build.py'))
        b = importlib.util.module_from_spec(sp); sp.loader.exec_module(b)
        self.assertIn('<li>重點一</li>', b.ad_body({'points': ['重點一', '重點二']}))
        self.assertIn('class="sum"', b.ad_body({'summary': '舊摘要'}))
        self.assertEqual(b.orig_line({'orig': 'A' * 61}), '')

    def test_one_per_source_and_yesterday_last(self):
        a1 = entry('a1', source=c.ADP, kind='interview'); a2 = entry('a2', source=c.ADP, kind='interview')
        t = entry('t1', source='The Autopian', kind='analysis'); cd = entry('cd1', source='Car Design TV', kind='analysis')
        got = [x['id'] for x in c.select([a1, a2, t, cd], {}, '2026-11-05', 3)]
        self.assertEqual(got.count('a1') + got.count('a2'), 1)
        got = [x['id'] for x in c.select([t, cd, entry('t0', source='The Autopian', kind='analysis')], {'t0': '2026-11-04'}, '2026-11-05', 1)]
        self.assertEqual(got, ['cd1'])

    def test_craft_filter_rejects_launch_news(self):
        news = 'The new model goes on sale in March with a price of $34,000, a 77 kWh battery, 300 hp and a range of 500 km. Deliveries start soon.'
        craft = 'The designer explains how the proportions, short overhangs and the DLO graphic were refined in clay; early sketches set the stance and the H-point packaging.'
        self.assertFalse(c.craft_ok({'kind': 'analysis'}, news))
        self.assertFalse(c.craft_ok({'kind': 'analysis', 'title_en': '欧州デザイン部門の人事を発表'}, craft))
        self.assertFalse(c.craft_ok({'kind': 'analysis', 'title_en': 'The Auto Show Design Roundup'}, craft))
        self.assertFalse(c.craft_ok({'kind': 'analysis', 'title_en': 'Designer appointed'}, craft))
        self.assertTrue(c.craft_ok({'kind': 'analysis'}, craft))
        self.assertIn(c.design_tag(craft), ('造型手法', '人因工程', '草圖與流程'))

    def test_back_issue_expires_after_12_months(self):
        old = entry('old', kind='issue_sample', due='2026-11-01', back_issue=True, release_date='2025-11-07')
        self.assertEqual([x['id'] for x in c.select([old], {}, '2026-11-07')], ['old'])
        self.assertEqual(c.select([old], {}, '2026-11-08'), [])

    def test_exclusion_uses_excerpt_and_usage(self):
        items = [entry('excluded', excerpt='Electric BATTERY materials'), entry('used', used=True), entry('okay')]
        self.assertEqual([x['id'] for x in c.select(items, {}, '2026-11-04', 3, 'battery')], ['okay'])

    def test_auto_two_triggers_and_date_window(self):
        for trigger in [entry('interview', kind='interview')]:
            self.assertEqual(len(c.select([trigger, entry('other', 'Car Design TV', 'analysis')], {}, '2026-11-04')), 2)
        self.assertEqual(len(c.select([entry(str(i)) for i in range(3)], {}, '2026-11-04')), 1)  # A&D max 1/day, no force-fill
        self.assertEqual(len(c.select([entry('old-interview', kind='interview', date='2026-10-01'), entry('one')], {}, '2026-11-04')), 1)


class SourceTests(unittest.TestCase):
    fixtures = Path(__file__).parent / 'fixtures/columns'

    def test_designboom_tiers_and_interviews_feed(self):
        interview = c.tier(entry('db', 'designboom', 'interview'))
        self.assertLess(interview, c.tier(entry('cbd', 'Car Body Design', 'making_of')))
        self.assertEqual(interview, c.tier(entry('mf', c.MF, 'interview')))
        self.assertGreater(interview, c.tier(entry('ad', c.AD, 'interview')))
        feed = b'''<rss xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel>
          <item><title>designer on a car</title><link>https://example.com/car</link><category>interviews</category><content:encoded>design story</content:encoded></item>
          <item><title>designer on a chair</title><link>https://example.com/chair</link><category>interviews</category><content:encoded>furniture story</content:encoded></item>
          <item><title>lego car design</title><link>https://example.com/lego</link><category>interviews</category><content:encoded>car story</content:encoded></item>
        </channel></rss>'''
        with patch.object(c, 'get', return_value=feed):
            got = list(c.rss('fixture', 'designboom', 'db-', 'Interviews'))
        self.assertEqual([(x['id'], x['kind']) for x in got], [('db-car', 'interview')])

    def test_new_rss_sources(self):
        with patch.object(c, 'get', return_value=(self.fixtures/'feeds.xml').read_bytes()):
            tv = list(c.rss('fixture', 'Car Design TV', 'cdtv-', 'Design Analysis'))
            self.assertEqual(tv[0]['url'], 'https://example.com/car?keep=yes')
            self.assertEqual(tv[0]['kind'], 'concept')
            self.assertEqual(tv[1]['kind'], 'analysis')
            ap = list(c.rss('fixture', 'The Autopian', 'ap-', 'Damn Good Design (Adrian Clarke)'))
            self.assertEqual([x['id'] for x in ap], ['ap-car'])
            wp = list(c.rss('fixture', 'Wallpaper*', 'wp-', 'Transportation'))
            self.assertEqual([x['id'] for x in wp], ['wp-car', 'wp-bicycle', 'wp-lamp'])
            dg = list(c.rss('fixture', 'Disegno', 'dg-', 'Disegno'))
            self.assertEqual([x['id'] for x in dg], ['dg-car', 'dg-review'])
            self.assertEqual(dg[0]['excerpt'], 'Public automotive teaser')
            self.assertEqual(dg[0]['date'], '2026-11-01')

    def test_design_rss_keywords_and_metadata(self):
        feed = '''<rss xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel>
          <item><title>カイエンの造形</title><link>https://example.com/131/</link>
            <description>デザイナーが語る</description><content:encoded>取材本文</content:encoded>
            <pubDate>Fri, 30 Oct 2026 03:01:00 +0000</pubDate></item>
          <item><title>開発秘話</title><link>https://example.com/132/</link><category>スケッチ</category></item>
          <item><title>トミカの造形</title><link>https://example.com/133/</link></item>
          <item><title>クルマの造形で占う今月の運勢</title><link>https://example.com/134/</link><category>占い</category></item>
          <item><title>カスタムパーツの造形</title><link>https://example.com/135/</link></item>
          <item><title>新車情報</title><link>https://example.com/136/</link>
            <content:encoded>本文にだけデザイナーが出る</content:encoded></item>
          <item><title>新型車が登場</title><link>https://example.com/137/</link>
            <description>デザイナーが造形を語る</description></item>
          <item><title>新型車が日本デビュー。ブランド伝統のデザイン要素を受け継ぎ</title>
            <link>https://example.com/138/</link><category>デザイン</category></item>
          <item><title>【カーデザインを語ろう2027】クルマのカタチ</title><link>https://example.com/139/</link></item>
          <item><title>マシュー・ウィーバー氏が日産デザインのトップに立つ</title><link>https://example.com/140/</link></item>
          <item><title>日本人デザイナー山下周一氏が語るカイエン</title><link>https://example.com/141/</link></item>
          <item><title>スケッチで見るクルマ</title><link>https://example.com/142/</link><category>用品</category></item>
          <item><title>スケッチから量産へ</title><link>https://example.com/143/</link><category>インタビュー</category></item>
          <item><title>The MINI He Designed</title><link>https://example.com/mini/</link></item>
          <item><title>The 6 Series Almost Never Happened</title><link>https://example.com/6-series-design-history/</link></item>
          <item><title>Behind the Z1</title><link>https://example.com/z1/</link><category>Design History</category></item>
          <item><title>BMW M3 Design Leaked In Trademark Filing</title><link>https://example.com/leak/</link></item>
          <item><title>Aero Kit For the New MINI</title><link>https://example.com/kit/</link><category>3D Design</category></item>
          <item><title>New mileages announced</title><link>https://example.com/new/</link><description>Design</description></item>
        </channel></rss>'''.encode()
        with patch.object(c, 'get', return_value=feed):
            cj = list(c.rss('fixture', c.CJ, 'cj-'))
            bb = list(c.rss('fixture', c.BB, 'bb-'))
        self.assertEqual([(x['id'], x['language'], x['kind']) for x in cj],
                         [('cj-131', 'ja', 'interview'), ('cj-139', 'ja', 'analysis'),
                          ('cj-140', 'ja', 'analysis'), ('cj-141', 'ja', 'interview'),
                          ('cj-143', 'ja', 'interview')])
        self.assertEqual(cj[0]['excerpt'], 'デザイナーが語る')
        self.assertEqual(cj[0]['date'], '2026-10-30')
        self.assertEqual([x['id'] for x in bb], ['bb-mini', 'bb-6-series-design-history', 'bb-z1'])
        self.assertTrue(all(x['grade'] == 'fallback' for x in bb))

    def test_rss_pagination_uses_unfiltered_dates_and_stops_at_cutoff(self):
        def feed(title, slug, date):
            return (f'<rss><channel><item><title>{title}</title><link>https://example.com/{slug}</link>'
                    f'<pubDate>{date}</pubDate></item></channel></rss>').encode()
        pages = [feed('新車', 'new', '2026-11-01'), feed('造形', 'design', '2026-10-30'),
                 feed('新車', 'older', '2026-10-01')]
        url = 'https://example.com/feed/'
        with patch.object(c, 'get', side_effect=pages) as get:
            self.assertEqual([x['id'] for x in c.recent_rss(url, c.CJ, 'cj-', '2026-10-29')], ['cj-design'])
        self.assertEqual([call.args[0] for call in get.call_args_list], [url, url+'?paged=2', url+'?paged=3'])

    def test_autocar_japan_listing(self):
        def card(post, title, date):
            return (f'<h2><a href="{post}">{title}</a></h2><div class="list-meta">'
                    f'<p class="date"><span>NEW</span>公開 : {date} 11:45</p><p>公開の抜粋</p></div>')
        first = (card('/post/1309913', '日本人デザイナーに訊く（前編）', '2027.01.01')
                 + card('/post/1309914', '日本人デザイナーに訊く（後編）', '2027.01.01')
                 + card('/post/999', '新車情報', '2026.12.31')
                 + card('https://example.com/post/888', 'デザイン', '2026.12.31')
                 + '<a href="/series/column21/page/2">次へ</a><h3><a href="/post/444">デザイン</a></h3>')
        second = card('/post/1287242', 'キーマンたちが語るベントレー', '2026.10.20')
        with patch.object(c, 'get', side_effect=[first.encode(), second.encode()]) as get:
            got = list(c.autocar_japan('2026-10-01'))
        self.assertEqual([x['id'] for x in got], ['aj-1309913', 'aj-1309914', 'aj-1287242'])
        self.assertEqual([(x['language'], x['date']) for x in got],
                         [('ja', '2027-01-01'), ('ja', '2027-01-01'), ('ja', '2026-10-20')])
        self.assertEqual([call.args[0] for call in get.call_args_list], [c.AJ_SERIES, c.AJ_SERIES+'/page/2'])

    def test_autocar_japan_article_follows_same_post_and_deduplicates(self):
        url = 'https://www.autocar.jp/post/1309913'
        pages = {
            url: '<article><p>第一段落</p><img src="/first.jpg"></article>'
                 '<a href="/post/1309913/3#s3">3</a><a href="/post/1309914/2">別の記事</a>'
                 '<a href="https://example.com/post/1309913/4">外部</a>',
            url+'/3': '<article><p>第一段落</p><p>第三段落</p><img src="/first.jpg"></article>'
                      '<a href="/post/1309913/2?ref=prev">2</a>',
            url+'/2': '<article><p>第二段落</p><img src="/second.jpg"></article>'
                      '<a href="/post/1309913/3">次へ</a>',
        }
        with patch.object(c, 'get', side_effect=lambda link: pages[link].encode()) as get:
            body, images, paid = c.read_article(url)
        self.assertEqual(body.split('\n\n'), ['第一段落', '第二段落', '第三段落'])
        self.assertEqual(images, ['https://www.autocar.jp/first.jpg', 'https://www.autocar.jp/second.jpg'])
        self.assertFalse(paid)
        self.assertEqual(get.call_count, 3)

    def test_source_body_extraction_ignores_reader_comments(self):
        noise = 'A reader comments about sketches, clay, proportions and aerodynamics. ' * 20
        for url, container in [('https://driventowrite.com/story/', 'entry-content'),
                               ('https://www.hagerty.com/media/design/story/', 'article_body'),
                               ('https://www.caranddriver.co.jp/newcar/130126/', 'post_body'),
                               ('https://www.bmwblog.com/story/', 'post-content')]:
            with self.subTest(url=url):
                raw = (f'<main><div class="{container}"><p>Editorial body.</p><img src="/photo.jpg"></div>'
                       f'<div id="comments"><p>{noise}</p></div></main>')
                body, images, paywalled = c.extract_article(raw, url)
                self.assertEqual(body, 'Editorial body.')
                self.assertEqual(images, [c.urllib.parse.urljoin(url, '/photo.jpg')])
                self.assertFalse(paywalled)

    def test_christophorus_uses_issue_date_and_article_intro(self):
        issue = 'https://christophorus.porsche.com/en/2026/421'
        mission = issue + '/showroom-mission-s.html'
        race = issue + '/racing.html'
        pages = {c.CH_HOME: f'<a href="{mission}">Showroom</a><a href="{race}">Racing</a>',
                 issue+'.html': '<title>04/2026 | Porsche Christophorus</title>',
                 mission: '<title>Showroom: Mission S | Porsche Christophorus</title>'
                          '<article><p>Chief designer Tobias Sühlmann on the Mission S.</p></article>',
                 race: '<title>Race report | Porsche Christophorus</title><article><p>Race results.</p></article>'}
        with patch.object(c, 'get', side_effect=lambda link: pages[link].encode()):
            rows = list(c.christophorus('2026-10-04'))
        self.assertEqual([(x['id'], x['date'], x['date_estimated']) for x in rows],
                         [('ch-showroom-mission-s.html', '2026-12-01', True)])

    def test_new_source_tiers_and_fallback_order(self):
        for source, kind, expected in [(c.DTW, 'analysis', 6), (c.HAG, 'analysis', 4),
                                       (c.HAG, 'interview', 4), (c.CJ, 'analysis', 3),
                                       (c.CJ, 'interview', 3), (c.AJ, 'interview', 3),
                                       (c.RG, 'analysis', 3), (c.CH, 'analysis', 4), (c.BB, 'analysis', 6)]:
            with self.subTest(source=source, kind=kind):
                self.assertEqual(c.tier(entry('new', source, kind)), expected)
        story = entry('older', c.DTW, 'analysis', grade='fallback',
                      excerpt='Sketches, design story, proportions and clay.')
        feature = entry('newer', 'Wallpaper*', 'analysis')
        self.assertEqual([x['id'] for x in c.select([story, feature], {}, '2026-11-04', 2)],
                         ['newer', 'older'])

    def test_page_publication_dates(self):
        for raw in ('<meta property="article:published_time" content="2026-11-30T01:00:00Z">', '<script type="application/ld+json">{"datePublished":"2026-11-30"}</script>', '<time datetime="2026-11-30">today</time>'):
            p = c.Page(raw)
            self.assertEqual(c.iso(p.meta.get('article:published_time') or next(c.values(p.scripts, 'datePublished'), None) or next(iter(p.times), None)), '2026-11-30')
        self.assertEqual(c.Page('<time>today</time>').times, [])

    def test_public_article_metadata_and_honda_slug_date(self):
        with patch.object(c, 'get', return_value=(self.fixtures/'article.html').read_bytes()):
            x = c.public_article(c.MF, 'mf-', 'https://motor-fan.jp/article/123/')
        self.assertEqual(x['id'], 'mf-123')
        self.assertEqual(x['kind'], 'interview')
        self.assertEqual(x['language'], 'ja')
        self.assertNotIn('Motor Fan', x['title_en'])
        self.assertEqual(x['excerpt'], 'Public teaser')
        self.assertEqual(x['date'], '2026-11-01')
        with patch.object(c, 'get', return_value=(self.fixtures/'honda.html').read_bytes()):
            x = c.public_article(c.HD, 'hd-', 'https://global.honda/jp/design/interview/202602crv/')
        self.assertEqual(x['date'], '2026-02-01')
        self.assertEqual(x['column'], 'Honda Design Interview')

    def test_disegno_brand_design_studios(self):
        self.assertTrue(c.disegno_keep('Inside the Mercedes-Benz design studio'))
        self.assertTrue(c.disegno_keep('Transportation design'))
        self.assertFalse(c.disegno_keep('Inside a furniture design studio'))

    def test_new_priorities_do_not_trigger_auto_two(self):
        for source in (c.MF, c.HD):
            x = entry('new', source, 'interview')
            self.assertEqual(c.tier(x), 2)
            self.assertEqual(len(c.select([x, entry('other')], {}, '2026-11-04')), 1)
        self.assertEqual(c.select([entry('removed', removed=True)], {}, '2026-11-04'), [])



class FileTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.stack = contextlib.ExitStack()
        for name, val in [('ROOT', self.root), ('Q', self.root/'data/columns_queue.json'), ('LOG', self.root/'data/columns_log.json'),
                          ('WEEKLY_STATE', self.root/'data/columns_weekly_state.json')]:
            self.stack.enter_context(patch.object(c, name, val))
        for name in ('recent_rss', 'autocar_japan', 'renault_group', 'christophorus'):
            self.stack.enter_context(patch.object(c, name, return_value=[]))
        self.stack.enter_context(patch.object(od, 'SAMPLES', self.root/'samples'))
        self.stack.enter_context(patch.object(od, 'STATE', self.root/'state.json'))
        self.stack.enter_context(contextlib.redirect_stdout(io.StringIO()))

    def tearDown(self):
        self.stack.close(); self.tmp.cleanup()

    def test_migrate_preserves_usage_and_commit_full_id(self):
        old = entry('a-long-id', kind='interview')
        c.save(self.root/'data/autodesign_queue.json', {'items': {'a-long-id': old}})
        c.save(self.root/'data/autodesign_log.json', {'used': {'a-long-id': '2026-11-01'}})
        c.migrate(); c.migrate()
        x = c.load(c.Q, {})['items']['ad-a-long-id']
        self.assertTrue(x['used']); self.assertEqual(x['source'], c.AD)
        c.commit('2026-11-04', ['ad-a-long-id'])
        self.assertEqual(c.load(c.LOG, {})['used']['ad-a-long-id'], '2026-11-04')

    def test_enqueue_crops_and_writer_metadata(self):
        from PIL import Image
        page = od.SAMPLES/'280/page_01.png'; page.parent.mkdir(parents=True)
        Image.new('RGB', (1600, 1100), 'white').save(page)
        crop = od.crop(280, '01', (0, 0, 1300, 500), 'detail')
        with Image.open(crop) as im: self.assertEqual(max(im.size), 1200)
        with self.assertRaisesRegex(ValueError, '45%'): od.crop(280, '01', (0, 0, 1600, 800), 'large')
        rec = dict(issue=280, overdrive_url='https://example.com/280')
        c.save(od.STATE, {'issues': {'280': rec}, 'last_issue': 280})
        with self.assertRaisesRegex(ValueError, 'notes'): od.add_section(280, 'T', [1], 'short', [str(crop)], '2026-11-04')
        notes = 'Key point read from the spread about microcar proportions, surfacing and early sketches. ' * 4
        od.add_section(280, 'Quadricycle planet', [1], notes, [str(crop), str(crop)], '2026-11-04')
        od.add_section(280, 'Pianeta quadriciclo', [1], notes, [str(crop)])
        q = c.load(c.Q, {})['items']
        self.assertEqual([x['due'] for x in q.values()], ['2026-11-04', '2026-11-07'])
        output = io.StringIO()
        with contextlib.redirect_stdout(output): c.pick('2026-11-04', 1, '', str(self.root/'img'))
        picked = json.loads(output.getvalue())[0]
        self.assertEqual(picked['sample_pages'], [1])
        self.assertEqual(picked['image']['credit'], 'Auto&Design No.280, via OverDrive sample')
        self.assertTrue((self.root/'img'/picked['image2']['file']).exists())

    def test_public_body_skip_and_three_downloads(self):
        paragraph = 'The designer explains proportions, clay process and recycled materials. ' * 20
        fixture = ('<nav><p>navigation</p></nav><meta property="og:image" content="/outside.jpg">'
                   '<main><article class="entry-content"><p>' + paragraph + '<b>Design quote.</b></p>'
                   '<footer><p>footer noise</p></footer><script>private()</script>'
                   '<img src="/logo.png"><img src="/tiny.jpg" width="100">'
                   '<img src="/vector.svg"><img src="/fallback.jpg" srcset="/small.jpg 300w, /large.jpg 1200w">'
                   + ''.join(f'<img src="/photo{i}.jpg">' for i in range(4)) + '</article></main>')
        body, images, paywall = c.extract_article(fixture, 'https://example.com/story')
        self.assertIn('Design quote.', body)
        self.assertNotIn('navigation', body); self.assertNotIn('footer noise', body)
        self.assertFalse(paywall)
        self.assertEqual(images[0], 'https://example.com/large.jpg')
        self.assertEqual(len(images), 5)
        rows = [entry('a-short'), entry('b-paid'), entry('c-good'), entry('cdn', 'Car Design News', 'interview')]
        c.save(c.Q, {'items': {x['id']: x for x in rows}})
        visited = []
        def fake_get(url):
            visited.append(url)
            if url.endswith('a-short'): return b'<article><p>Teaser only</p></article>'
            if url.endswith('b-paid'): return ('<script type="application/ld+json">{"isAccessibleForFree":false}</script>' + fixture).encode()
            if url.endswith('c-good'): return fixture.encode()
            if url.endswith('cdn'): self.fail('CDN should never be fetched')
            return b'image bytes'
        output = io.StringIO()
        with patch.object(c, 'get', side_effect=fake_get), contextlib.redirect_stdout(output):
            c.pick('2026-11-04', 4, '', str(self.root/'img'))
        result = json.loads(output.getvalue())
        self.assertEqual(len(result), 1)
        picked = result[0]
        self.assertEqual(picked['body'], body)
        self.assertEqual(len(picked['images']), 5)
        self.assertEqual(len(picked['more_images']), 1)
        self.assertEqual(len(list((self.root/'img').iterdir())), 3)
        self.assertEqual(picked['image2']['file'], 'c-good-2.jpg')
        queue = c.load(c.Q, {})['items']
        self.assertEqual(queue['a-short']['skipped_reason'], 'body_too_short')
        self.assertEqual(queue['b-paid']['skipped_reason'], 'paywalled')
        self.assertEqual(queue['cdn']['skipped_reason'], 'paywalled')
        self.assertGreater(c.tier(rows[-1]), c.tier(entry('core', 'Core77', 'analysis')))

    def test_pick_and_rescore_share_autocar_japan_pagination(self):
        url = 'https://www.autocar.jp/post/1309913'
        row = entry('aj-1309913', c.AJ, 'interview', url=url, language='ja')
        c.save(c.Q, {'items': {row['id']: row}})
        text1 = 'デザイナーはスケッチでプロポーションを検討した。'
        text2 = 'クレイモデルでキャラクターラインとシルエットを確認した。' * 32
        pages = {url: f'<article><p>{text1}</p><a href="/post/1309913/2">2</a></article>',
                 url+'/2': f'<article><p>{text2}</p></article>'}
        output = io.StringIO()
        with patch.object(c, 'get', side_effect=lambda link: pages[link].encode()) as get:
            with contextlib.redirect_stdout(output):
                c.pick('2026-11-04', 1, '', None, dry_run=True)
            c.rescore(fetch_body=True)
        picked = json.loads(output.getvalue())[0]
        self.assertEqual(picked['body'], text1+'\n\n'+text2)
        self.assertEqual(picked['language'], 'ja')
        self.assertTrue(c.load(c.Q, {})['items'][row['id']]['craft_ok'])
        self.assertEqual([call.args[0] for call in get.call_args_list], [url, url+'/2'] * 2)

    def test_seed_and_backfill(self):
        rec = dict(issue=280, crid='x', overdrive_url='https://example.com/280')
        with patch.object(od, 'discover', return_value={280:rec}), patch.object(od, 'capture', return_value=['page']) as cap:
            od.check('2026-11-04', seed=True)
            cap.assert_not_called(); self.assertFalse(c.Q.exists())
            self.assertEqual(c.load(od.STATE, {})['last_issue'], 280)
            od.check('2026-11-04', seed=True, backfill=True)
            cap.assert_called_once(); self.assertIn('280', c.load(od.STATE,{})['pending_sections'])

    def test_new_homepages_limit_duplicates_and_failure_isolation(self):
        mf_home = c.Page(''.join(f'<a href="/article/{i}/">article</a>' for i in range(20)))
        honda_home = c.Page('<a href="/jp/design/interview/202610crv/">Honda</a>')
        article = c.Page((SourceTests.fixtures/'article.html').read_text())
        honda = c.Page((SourceTests.fixtures/'honda.html').read_text())
        visited = []
        def fake_page(url):
            visited.append(url)
            if url == 'https://motor-fan.jp/publisher/carstyling-jp/': return mf_home
            if url == 'https://global.honda/jp/design/': return honda_home
            if '/article/' in url: return article
            if '/design/interview/' in url: return honda
            raise RuntimeError('non-200 source')
        with patch.object(c, 'rss', side_effect=RuntimeError('non-200 feed')), patch.object(c, 'page', side_effect=fake_page), patch.object(c, 'today', return_value='2026-11-04'), contextlib.redirect_stderr(io.StringIO()):
            c.fetch(75)
            self.assertEqual(sum('/article/' in url for url in visited), 15)
            items = c.load(c.Q, {})['items']
            self.assertEqual(len(items), 16)
            self.assertEqual(items['hd-202610crv']['date'], '2026-10-01')
            visited.clear()
            c.fetch(75)
            self.assertEqual(sum('/article/' in url for url in visited), 5)
            self.assertFalse(any('/design/interview/' in url for url in visited))

    def test_cdtv_timeout_does_not_block_other_sources(self):
        def fake_rss(url, source, prefix, label):
            if source == 'Car Design TV': raise TimeoutError('timeout')
            if source == 'The Autopian': return [entry('other', source, 'analysis', date='2026-11-04')]
            return []
        errors = io.StringIO()
        with patch.object(c, 'rss', side_effect=fake_rss), patch.object(c, 'page', side_effect=RuntimeError('offline')), patch.object(c, 'today', return_value='2026-11-04'), contextlib.redirect_stderr(errors):
            c.fetch(14)
        self.assertIn('Car Design TV: timeout, skipped', errors.getvalue())
        self.assertIn('other', c.load(c.Q, {})['items'])

    def test_weekly_fetch_gating_cutoff_force_and_failure_isolation(self):
        c.save(c.WEEKLY_STATE, {c.RG: '2026-11-01', c.CH: '2026-11-02'})
        old = entry('older-bmw', c.BB, 'analysis', date='2026-09-01')
        hag = entry('older-hagerty', c.HAG, 'analysis', date='2026-09-01')
        calls = []

        def recent_feed(url, source, prefix, cutoff):
            if source == c.BB:
                calls.append((source, cutoff))
                return [old]
            return []

        def renault():
            calls.append(c.RG)
            raise TimeoutError('offline')

        def porsche(cutoff):
            calls.append((c.CH, cutoff))
            return []

        errors = io.StringIO()
        with patch.object(c, 'rss', side_effect=lambda url, source, prefix, label=None: [hag] if source == c.HAG else []), \
             patch.object(c, 'page', side_effect=RuntimeError('offline')), \
             patch.object(c, 'recent_rss', side_effect=recent_feed), \
             patch.object(c, 'renault_group', side_effect=renault), \
             patch.object(c, 'christophorus', side_effect=porsche), \
             patch.object(c, 'today', return_value='2026-11-08') as date, contextlib.redirect_stderr(errors):
            c.fetch(14)
            self.assertEqual(calls, [c.RG, (c.BB, '2026-08-10')])
            self.assertEqual(list(c.load(c.Q, {})['items']), ['older-bmw'])
            self.assertEqual(c.load(c.WEEKLY_STATE, {}), {c.RG: '2026-11-08', c.CH: '2026-11-02', c.BB: '2026-11-08'})
            date.return_value = '2026-11-09'
            calls.clear()
            c.fetch(14)
            self.assertEqual(calls, [(c.CH, '2026-08-11')])
            calls.clear()
            c.fetch(14, force_weekly=True)
            self.assertEqual(calls, [c.RG, (c.CH, '2026-08-11'), (c.BB, '2026-08-11')])
        self.assertIn(f'{c.RG}: offline', errors.getvalue())

    def test_cdtv_subprocess_timeouts_log_exactly(self):
        import subprocess
        for exc in (subprocess.CalledProcessError(28, 'curl'), subprocess.TimeoutExpired('curl', 16)):
            def fake_rss(url, source, prefix, label):
                if source == 'Car Design TV': raise exc
                return []
            errors = io.StringIO()
            with self.subTest(exc=exc), patch.object(c, 'rss', side_effect=fake_rss), patch.object(c, 'page', side_effect=RuntimeError('offline')), contextlib.redirect_stderr(errors):
                c.fetch(14)
            self.assertIn('Car Design TV: timeout, skipped', errors.getvalue().splitlines())

    def test_machinery_craft_and_priority(self):
        title = 'Case IH combine designer interview'
        body = 'The designer explains early sketches, clay models, proportions, visibility and ergonomic design process.'
        tractor = entry('tractor', 'Disegno', 'analysis', title_en=title, excerpt=body)
        car = entry('car', 'The Autopian', 'analysis', title_en='Car designer interview', excerpt=body)
        self.assertTrue(c.craft_ok(tractor, title + ' ' + body))
        self.assertTrue(c.craft_ok(car, body))
        self.assertTrue(c.disegno_keep(title)); self.assertTrue(c.core77_keep(title))
        self.assertFalse(c.core77_keep('Bicycle lamp design'))
        self.assertFalse(c.craft_ok(tractor, 'Combine price $500000, on sale with 400 hp and 20 kWh.'))
        self.assertEqual(c.select([tractor, car], {}, '2026-11-04', 1)[0]['id'], 'car')
        self.assertEqual(c.select([tractor], {}, '2026-11-04', 1)[0]['id'], 'tractor')

    def test_core77_existing_cleanup(self):
        c.save(c.Q, {'items': {x['id']: x for x in [entry('lamp', 'Core77', 'analysis', title_en='Lamp design - Core77'), entry('car', 'Core77', 'analysis', title_en='Car design - Core77')]}})
        with patch.object(c, 'rss', side_effect=RuntimeError('offline')), patch.object(c, 'page', side_effect=RuntimeError('offline')), contextlib.redirect_stderr(io.StringIO()):
            c.fetch(75)
        items = c.load(c.Q, {})['items']
        self.assertTrue(items['lamp']['removed'])
        self.assertEqual(items['car']['title_en'], 'Car design')

    def test_cdn_teaser_only_paywall_and_failure_isolation(self):
        home = c.Page('<a href="/designers/smith-talks/123">x</a><a href="/cars/person-appointed/124">x</a>')
        article = c.Page('<meta property="og:title" content="Smith talks"><meta property="og:description" content="Public teaser"><script type="application/ld+json">{"datePublished":"2026-11-01","isAccessibleForFree":false,"articleBody":"PRIVATE BODY"}</script>')
        def fake_page(url):
            if url == 'https://www.cardesignnews.com/': return home
            if '/designers/' in url: return article
            raise RuntimeError('source unavailable')
        with patch.object(c, 'rss', side_effect=RuntimeError('feed unavailable')), patch.object(c, 'page', side_effect=fake_page), patch.object(c, 'today', return_value='2026-11-04'), contextlib.redirect_stderr(io.StringIO()): c.fetch(75)
        items = list(c.load(c.Q,{})['items'].values())
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]['excerpt'], 'Public teaser')
        self.assertTrue(items[0]['paywalled']); self.assertEqual(items[0]['kind'], 'interview')


if __name__ == '__main__': unittest.main()
