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
                    self.assertIn(p.name, log[n]['補齊方式'])
                    self.assertIn('補上後可', log[n]['補齊方式'])
                    self.assertIn(log[n]['執行'], ('待補件','部分完成'))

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

    def test_continue(self):
        import subprocess
        import sys
        for name in ['links','before_pairs']:
            (self.d / (name+'.csv')).unlink()
        out=self.d.parent/'report'
        cmd=[sys.executable,str(run.ROOT/'run.py'),'--data',str(self.d),'--out',str(out),'--only','38,28,13','--watch',str(self.d.parent/'seen')]
        r=subprocess.run(cmd,capture_output=True,text=True)
        self.assertEqual(r.returncode,2,r.stderr)
        parts=json.loads((out/'partial.json').read_text(encoding='utf8'))
        self.assertEqual(len(parts['38']),6)
        self.assertEqual([x['平均排名'] for x in parts['28'] if '平均排名' in x],[12,6])
        self.assertFalse(any('零連入' in str(x) or '警報' in str(x) for x in parts.values()))
        self.assertEqual(set(json.loads((out/'results.json').read_text(encoding='utf8'))),{'13'})
        self.assertFalse(list((self.d.parent/'seen').glob('*.json')))
        self.assertIn('source,target',(out/'required_38.csv').read_text(encoding='utf-8-sig'))
        self.assertIn('partial_28.csv',(out/'report.html').read_text(encoding='utf8'))

    def test_keep_comparable_dimensions(self):
        (self.d/'after_query.csv').unlink()
        for same in [True, False]:
            if not same:
                self.c['device']='MOBILE'
            parts={}
            with contextlib.redirect_stdout(io.StringIO()):
                evidence.assess(self.d,self.c,['01'],run.TITLES,run.read,run.run,partial=parts)
            diff={r['對象']:r['差額'] for r in parts['01'] if r.get('維度')=='device'}
            self.assertEqual(diff,{'DESKTOP':-40,'MOBILE':-10} if same else {})

    def test_unavailable(self):
        for state in ['partial','denied','failed','not_connected']:
            (self.d/'sources.json').write_text(json.dumps({'links':state}),encoding='utf8')
            parts={}
            with contextlib.redirect_stdout(io.StringIO()):
                _,log=evidence.assess(self.d,self.c,['38'],run.TITLES,run.read,run.run,partial=parts)
            self.assertEqual(log['38']['執行'],'部分完成')
            self.assertEqual(any(r['來源']=='links.csv' for r in parts['38']),state=='partial')

    def test_recommendations(self):
        _,log=self.assess('09','11','28','38','71')
        self.assertIn('2 列',log['09']['證據與缺口'])
        self.assertIn('租屋整理',log['11']['選用補充'])
        self.assertIn('/blog/d',log['71']['補齊方式'])
        self.assertEqual(log['38']['補齊方式'],'無須補件')
        self.assertFalse(log['28']['選用補充'])
        (self.d/'before_pairs.csv').unlink()
        _,log=self.assess('28')
        msg=log['28']['補齊方式']
        for part in ('前期','before_pairs.csv','position','GSC','前十'):
            self.assertIn(part,msg)
        self.assertNotIn('after_pairs.csv',msg)

    def test_recommend_column(self):
        (self.d/'links.csv').write_text('source,target,anchor\na,b,x\n',encoding='utf8')
        _,log=self.assess('38')
        self.assertIn('links.csv（area）',log['38']['補齊方式'])
        self.assertNotIn('urls.csv',log['38']['補齊方式'])

    def test_no_spurious_config(self):
        (self.d/'scope.csv').unlink()
        _,log=self.assess('13')
        self.assertNotIn('config.json',log['13']['補齊方式'])
        self.assertIn('scope.csv',log['13']['選用補充'])

    def test_archives(self):
        for key in run.GROUPS:
            with zipfile.ZipFile(run.ROOT / 'claude_uploads' / ('seo_' + key + '.zip')) as z:
                for item in z.namelist():
                    self.assertEqual(z.read(item), (run.ROOT / 'skills' / item).read_bytes())
                for name in ('run.py', 'checks.py', 'evidence.py', 'answers/expected.json', 'titles.json'):
                    self.assertEqual(z.read('seo-' + key + '/' + name), (run.ROOT / name).read_bytes())


if __name__ == '__main__':
    unittest.main()
