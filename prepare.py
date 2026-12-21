"""Create empty personal templates, never mixing in demo rows."""
from pathlib import Path
import argparse,json
p=argparse.ArgumentParser()
p.add_argument('destination',type=Path);p.add_argument('--headers',action='store_true');a=p.parse_args()
a.destination.mkdir(parents=True,exist_ok=False)
demo=Path(__file__).resolve().parent/'demo'
c=json.loads((demo/'config.json').read_text(encoding='utf-8-sig'))
c.update(property='',home='',final=False,brands=[],exclude=[],groups={},cutoff='',periods=[],expected_products=None)
(a.destination/'config.json').write_text(json.dumps(c,indent=2,ensure_ascii=False),encoding='utf8')
if a.headers:
 for f in demo.glob('*.csv'):
  (a.destination/f.name).write_text(f.read_text(encoding='utf-8-sig').splitlines()[0]+'\n',encoding='utf-8-sig')
print(a.destination.resolve())
