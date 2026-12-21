"""Run via a scheduler. Only local notifications and files."""
import argparse,sys,subprocess
from datetime import datetime
from pathlib import Path
from gsc import pull
p=argparse.ArgumentParser()
p.add_argument('config_folder',type=Path);p.add_argument('history',type=Path);p.add_argument('--days',type=int,default=7)
p.add_argument('--popup',action='store_true')
a=p.parse_args();d=a.history/datetime.now().strftime('run_%Y%m%d_%H%M%S_%f')
d.mkdir(parents=True)
try:
 pull(a.config_folder,d/'data','monitor',a.days)
 subprocess.run([sys.executable,str(Path(__file__).with_name('run.py')),'--data',str(d/'data'),'--only','monitor','--watch',str(a.history/'seen'),'--out',str(d/'result')],check=True)
 message=(d/'result'/'alerts.txt').read_text(encoding='utf8')
except Exception as exc:
 (d/'failed.txt').write_text('取數或分析失敗，這不是零警報。請核對設定與命令輸出。',encoding='utf8')
 raise
if a.popup and message!='本次無新增警報':
 import tkinter as tk
 from tkinter import messagebox
 tk.Tk().withdraw();messagebox.showinfo('SEO 警報',message[:700]+'\n'+str(d))
