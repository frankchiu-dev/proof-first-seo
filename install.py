"""Project-only installation. Refuses existing skill folders."""
from pathlib import Path
import argparse,shutil
ROOT=Path(__file__).resolve().parent
p=argparse.ArgumentParser()
p.add_argument('client',choices=['codex','claude','both'])
p.add_argument('project',type=Path)
a=p.parse_args()
if not a.project.is_dir():p.error('請指定現有專案資料夾')
todo=[]
for key,base in [('codex','.agents'),('claude','.claude')]:
 if a.client not in (key,'both'):continue
 for path in (ROOT/'skills').iterdir():
  if not (path/'SKILL.md').is_file():continue
  dest=a.project.resolve()/base/'skills'/path.name
  if not dest.resolve().is_relative_to(a.project.resolve()) or dest.exists():p.error('已存在或路徑無效 '+str(dest))
  todo.append((path,dest))
for src,dst in todo:
 shutil.copytree(src,dst);print(dst)
print('完成',len(todo),'組。回到該專案，重新開啟工作階段。')
