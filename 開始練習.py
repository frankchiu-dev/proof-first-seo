from pathlib import Path
import subprocess,sys,webbrowser
from datetime import datetime
from tkinter import messagebox,Tk
root=Tk();root.withdraw()
base=Path(__file__).resolve().parent
out=base/('report_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
try:
 r=subprocess.run([sys.executable,'-X','utf8',str(base/'run.py'),'--verify','--out',str(out)],capture_output=True,encoding='utf8')
 if r.returncode:raise ValueError(r.stderr)
 webbrowser.open((out/'report.html').as_uri())
 messagebox.showinfo('白話文商學院','已核對 52 項範例。報表位置：'+str(out))
except Exception as e:messagebox.showerror('無法完成',str(e))

