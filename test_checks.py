"""Offline acceptance tests for the evidence gates."""
import contextlib
import io
import json
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path

import checks
import evidence
import run


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name) / 'data'
        shutil.copytree(run.ROOT / 'demo', self.d)
        self.c = json.loads((self.d / 'config.json').read_text(encoding='utf-8-sig'))

    def assess(self, *ids):
        with contextlib.redirect_stdout(io.StringIO()):
            return evidence.assess(self.d, self.c, ids, run.TITLES, run.read, run.run)

    def test_missing(self):
        self.assertEqual(len(run.TITLES), 52)
        for n in run.TITLES:
            for k in checks.needs(n):
                with self.subTest(n=n, source=k):
                    p = self.d / (k + '.csv')
                    src = p.read_bytes()
                    p.unlink()
                    rows, log = self.assess(n)
                    p.write_bytes(src)
                    self.assertNotIn(n, rows)
                    self.assertIn(p.name, log[n]['證據與缺口'])
                    self.assertEqual(log[n]['執行'], '停止')

    def test_independent(self):
        for key in ('not_connected', 'denied', 'failed', 'partial'):
            (self.d / 'sources.json').write_text(json.dumps({'links': key}), encoding='utf8')
            rows, log = self.assess('11', '38')
            self.assertEqual(set(rows), {'11'})
            self.assertEqual(log['38']['狀態'], evidence.STATES[key])

    def test_zero(self):
        self.assertEqual(self.assess('13')[1]['13']['狀態'], '已查為零')
        (self.d / 'sources.json').write_text('{"after_query":"zero"}', encoding='utf8')
        self.assertFalse(self.assess('13')[0])
        for bad in ['query,clicks,impressions\n', 'query,impressions\nabc,600\n']:
            (self.d / 'after_query.csv').write_text(bad, encoding='utf8')
            self.assertFalse(self.assess('13')[0])

    def test_scope(self):
        p = self.d / 'scope.csv'
        s = p.read_text(encoding='utf-8-sig')
        for text in [s.replace('ALL', 'usa', 1), s.replace(',no', ',yes')]:
            p.write_text(text, encoding='utf8')
            self.assertFalse(self.assess('03', '28', '29')[0])
        p = self.d / 'changes.csv'
        p.write_text(p.read_text(encoding='utf-8-sig').replace('09-20', '09-21'), encoding='utf8')
        self.assertFalse(self.assess('80')[0])

    def test_crawl(self):
        self.c['warnings'] = ['blocked']
        rows, log = self.assess('38', '65', '66', '73', '70')
        self.assertEqual(set(rows), {'70'})
        self.assertEqual(rows['70'][0]['最終'], '404')

    def test_archives(self):
        for key in run.GROUPS:
            with zipfile.ZipFile(run.ROOT / 'claude_uploads' / ('seo_' + key + '.zip')) as z:
                for item in z.namelist():
                    self.assertEqual(z.read(item), (run.ROOT / 'skills' / item).read_bytes())
                for name in ('run.py', 'checks.py', 'evidence.py', 'answers/expected.json', 'titles.json'):
                    self.assertEqual(z.read('seo-' + key + '/' + name), (run.ROOT / name).read_bytes())


if __name__ == '__main__':
    unittest.main()
