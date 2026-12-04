"""Offline regressions for newsroom parsing and published-topic matching."""
import unittest
from unittest.mock import patch
import contextlib
import io
from pathlib import Path
import cmf_newsrooms as cmf
import recent_car_topics as topics

class QualityTests(unittest.TestCase):
    def test_newsroom_parser_and_failure_isolation(self):
        html = '<div class="u-newsList__item"><a href="/global/news/123.php">New recycled materials for automotive seating</a><a href="/global/news/124.php">Company financial results for the year</a></div>'
        rows = cmf.parse(html, 'https://www.toyota-boshoku.com/global/news/')
        self.assertEqual(len(rows), 2)
        self.assertIn('seating', rows[0][0])
        with patch.object(cmf, 'SOURCES', {'bad': ['https://bad'], 'good': ['https://www.toyota-boshoku.com/global/news/']}), patch.object(cmf, 'fetch', side_effect=[TimeoutError('timeout'), html]), contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            cmf.main()
        self.assertIn('bad: skipped', err.getvalue()); self.assertIn('good: OK', out.getvalue())

    def test_saved_newsroom_snapshots(self):
        fixtures = Path(__file__).parent / 'fixtures/newsrooms'
        antolin = cmf.parse((fixtures / 'antolin_pr.html').read_text(), cmf.SOURCES['Antolin'][0])
        titles = [title for title, _ in antolin]
        self.assertEqual(len(antolin), 5)
        self.assertTrue(any('Mobility Audio Innovations Announce New Patent' in t for t in titles))
        self.assertTrue(any('net profit' in t for t in titles))
        self.assertTrue(any('IZB Fair 2026' in t for t in titles))
        self.assertTrue(all(url.startswith('https://www.antolin.com/en/') for _, url in antolin))
        home = cmf.parse((fixtures / 'antolin_home.html').read_text(), cmf.SOURCES['Antolin'][1])
        self.assertTrue(home)
        self.assertNotIn('Skip to main content', [t for t, _ in home])
        global_rows = cmf.parse((fixtures / 'boshoku_global.html').read_text(), cmf.SOURCES['Toyota Boshoku'][0])
        self.assertTrue(any('Milan Design Week 2026' in t for t, _ in global_rows))
        self.assertTrue(any('new plant' in t for t, _ in global_rows))
        self.assertFalse(any(t in ('News', 'Topics', 'Exhibition Information', 'Past Exhibitions', 'News Release') for t, _ in global_rows))
        self.assertTrue(all(url.endswith('.php') for _, url in global_rows))
        us = cmf.parse((fixtures / 'boshoku_us.html').read_text(), cmf.SOURCES['Toyota Boshoku'][1])
        self.assertTrue(us)

    def test_real_recent_topics(self):
        rows = topics.recent('2026-12-04', ['2026-12-04'])
        bad = {'ford 2027', 'ford 2028', 'toyota 2027', 'bmw m', 'vw id.', 'id. light', 'jaguar type', 'fiat paints'}
        self.assertFalse(bad & rows.keys())
        self.assertTrue({'audi q9', 'bmw ix1', 'fiat 500', 'bmw 3', 'bmw 5', 'bmw 7', 'lexus es', '911 GT3', '魏牌藍山'} <= rows.keys())
        self.assertEqual(topics.check('Ford 2028 forecast', rows)[0], 'NEW')
        self.assertEqual(topics.check('第二代魏牌藍山再報導', rows)[0], 'REPEAT')
        self.assertEqual(topics.check('Wey Blue Mountain 再報導', rows)[0], 'REPEAT')
        self.assertEqual(topics.check('Porsche 911 GT3 新塗裝', rows)[0], 'REPEAT')
        self.assertEqual(topics.check('Hyundai Santa Fe 小改款預告', rows)[0], 'NEW')
        self.assertEqual(topics.check('魏牌藍山售價公布：30萬元', rows)[0], 'REPEAT_BUT_NEW_INFO')
        self.assertTrue(any(date == '2026-11-29' and section == 'cmf' for date, section, _ in rows['911 GT3']))
        self.assertFalse(any(date == '2026-10-27' for date, _, _ in rows['魏牌藍山']))

if __name__ == '__main__': unittest.main()
