"""Proof-First SEO. Offline analysis; no network access."""
import checks,evidence
import argparse,csv,json,html,math,sys,re,hashlib,os
from pathlib import Path
from datetime import datetime,date,timedelta
from urllib.parse import urlsplit,urldefrag
from collections import Counter,defaultdict
ROOT=Path(__file__).resolve().parent
TITLES=json.loads((ROOT/'titles.json').read_text(encoding='utf-8-sig'))
GROUPS={'traffic':'01 05 06 07 08 09','keywords':'11 12 13 15 16','monitor':'03 27 28 29','site':'31 34 37 38 45','inspection':'33','ai':'48'}
GROUPS.update(checks.GROUPS)
ALIASES={'query':'熱門查詢|查詢|查詢字詞|top queries|queries','page':'網頁|熱門網頁|網址|top pages|pages|url','device':'裝置|devices','country':'國家/地區|國家／地區|國家|countries','clicks':'點擊|點擊次數|點擊總數|總點擊次數|total clicks','impressions':'曝光|曝光次數|曝光總數|總曝光次數|total impressions','position':'平均排名|排名|average position'}
def check(ok,s):
 if not ok:raise ValueError(s)
def cell(x):
 return str(x).strip()
def number(s,pos=False):
 s=cell(s)
 if re.fullmatch(r'\d{1,3}(,\d{3})+(\.\d+)?',s):s=s.replace(',','')
 check(re.fullmatch(r'\d+(\.\d+)?',s),f'數字缺漏或非英文小數格式 {s!r}')
 x=float(s);check(math.isfinite(x) and (x>=1 if pos else x.is_integer()),'數值超出範圍 '+s)
 return x if pos else int(x)
def ratio(a,b):return round(100*a/b,3) if b else '無法計算'
def read(d,name,keys='',raw=False):
 p=d/(name+'.csv')
 check(p.is_file(),'缺少 '+p.name)
 with p.open(encoding='utf-8-sig',newline='') as f:
  r=csv.DictReader(f);h=[cell(k).lower() for k in (r.fieldnames or [])]
  h=[next((k for k,v in ALIASES.items() if col in v.split('|')),col) if col not in keys.split() else col for col in h]
  check(len(h)==len(set(h)) and set(keys.split())<=set(h),p.name+' 欄名重複或缺少 '+str(set(keys.split())-set(h)))
  r.fieldnames=h;out=[]
  for j,a in enumerate(r,2):
   check(None not in a and None not in a.values(),f'{p.name} 第 {j} 列欄數不符')
   a={k:v.strip() for k,v in a.items()}
   try:
    for k in ('clicks','impressions','position'):
     if not raw and k in a and (k!='position' or a[k]):a[k]=number(a[k],k=='position')
   except ValueError as e:raise ValueError(f'{p.name} 第 {j} 列 {e}')
   out.append(a)
  return out
def validate(c,count=2):
 for k in ('property','country','device','search_type'):check(c.get(k),'config 缺少 '+k)
 check(c.get('final') is True,'請確認已結算日期並設定 final')
 ps=c['periods'][-count:];check(len(ps)==count,'需要更多期間')
 end=None;length=set()
 for a,b in ps:
  a,b=map(date.fromisoformat,(a,b))
  check(a<=b<date.today() and (not end or a==end+timedelta(days=1)),'日期須已過、連續且不重疊')
  length.add((b-a).days);end=b
 check(len(length)==1,'期間天數不同')
def index(rows,key):
 a={}
 for r in rows:
  k=tuple(r[s] for s in key.split());check(all(k) and k not in a,'索引重複或空白 '+str(k))
  a[k]=r
 return a
def run(d,c,n,omit_extra=False):
 res=[]
 def add(**kw):res.append(kw)
 def rows(name,keys=''):return read(d,name,keys)
 def single(name):
  a=rows(name,'clicks impressions');check(len(a)==1,name+' 應只有一行合計');return a[0]
 def table(key,t='after'):
  a=rows(t+'_'+key,key+' clicks impressions');check(a,'明細為空 '+key)
  return {k[0]:v for k,v in index(a,key).items()}
 def diff(key):
  b,a=table(key,'before'),table(key)
  for k in sorted(b.keys()|a.keys(),key=lambda k:(k not in b or k not in a,a.get(k,{}).get('clicks',0)-b.get(k,{}).get('clicks',0),k)):
   u,v=b.get(k,{}),a.get(k,{})
   add(維度=key,項目=k,前期=u.get('clicks',''),本期=v.get('clicks',''),差額=v['clicks']-u['clicks'] if u and v else '僅單期',前曝光=u.get('impressions',''),後曝光=v.get('impressions',''),前CTR百分比=ratio(u['clicks'],u['impressions']) if u else '',後CTR百分比=ratio(v['clicks'],v['impressions']) if v else '')
  return sum(r['clicks'] for r in b.values()),sum(r['clicks'] for r in a.values())
 if n=='07':check(c['groups'] and all(c['groups'].values()),'請提供 groups 路徑規則')
 if n=='09':date.fromisoformat(c['cutoff'])
 if n=='34':check(c.get('sitemap',True),'第 34 項需提供網站地圖')
 if n in ['37','45']:check(rows('render' if n=='37' else 'meta'),'未取得頁面內容')
 if n=='38':check(c.get('home'),'需要 home 首頁網址')
 if n=='38' and 'parsed' in c:check(c['parsed']>0,'沒有成功解析的頁面')
 if n in ['31','38','65','66','67','68','69','73']:
  for row in rows('links','source target'):
   check(row['source'] and row['target'],'links.csv 來源或目的網址空白')
 if n in checks.SPEC:
  if n in ['53','55','57','59','63','64']:validate(c,2)
  if n in ['56','60','61']:validate(c,1)
  return checks.analysis(n,c,lambda f,cols:read(d,f,cols,raw=n=='54'),index,ratio)
 if n not in GROUPS['site'].split()+['33']:validate(c,3 if n=='29' else 1 if n in '06 07 08 09 11 12 13'.split() else 2)
 if n in ['01','05']:
  x,y=[single(t+'_total')['clicks'] for t in ('before','after')]
  add(維度='全站',項目='報表總計',前期=x,本期=y,差額=y-x)
  for key in (['country'] if n=='05' else ['page','query','device']):
   b,a=diff(key);add(維度=key,項目='總計減明細（勿跨維度相加）',前期=x-b,本期=y-a,差額=y-a-x+b)
  if not omit_extra and n=='01' and all((d/(t+'_pairs.csv')).exists() for t in ['before','after']):
   pair=[index(rows(t+'_pairs','page query clicks impressions'),'page query') for t in ['before','after']]
   falling={r['項目'] for r in res if r['維度']=='page' and isinstance(r['差額'],int) and r['差額']<0}
   for key in sorted(set(pair[0])|set(pair[1])):
    if key[0] not in falling:continue
    u,v=[tab.get(key,{}).get('clicks') for tab in pair]
    add(維度='下降頁的可見查詢',項目=' | '.join(key),前期=u if u!=None else '',本期=v if v!=None else '',差額=v-u if None not in [u,v] else '僅單期')
 elif n=='06':
  sums=Counter();check(c['brands'] and all(i.strip() for i in c['brands']+c.get('exclude',[])),'品牌詞或排除詞不可空白')
  for k,v in table('query').items():
   match=lambda words:next((s for s in words if s.casefold() in k.casefold()),'')
   ex=match(c.get('exclude',[]));hit=match(c['brands']);tag='品牌' if hit and not ex else '其他可見'
   sums[tag]+=v['clicks'];add(查詢=k,組別=tag,命中=hit,排除=ex,點擊=v['clicks'])
  total=single('after_total')['clicks']
  for tag in ['品牌','其他可見']:add(查詢='小計',組別=tag,點擊=sums[tag])
  add(查詢='總計減明細',組別='未分類差額',點擊=total-sum(sums.values()))
 elif n in ['07','08','09']:
  a=table('page');total=sum(v['clicks'] for v in a.values());sums=Counter();counts=Counter()
  if n=='09':dates=index(rows('published','page published'),'page')
  for j,(u,v) in enumerate(sorted(a.items(),key=lambda kv:-kv[1]['clicks']),1):
   pub='';hits=[]
   if n=='07':
    hits=[t for t,p in c['groups'].items() if urlsplit(u).path.startswith(p)]
    tag=hits[0] if len(hits)==1 else '規則重疊' if hits else '未分類'
   if n=='08':tag='排名 '+str(j)
   if n=='09':
    pub=dates.get((u,),{}).get('published','');tag='日期不明' if not pub else '新文' if date.fromisoformat(pub)>=date.fromisoformat(c['cutoff']) else '舊文'
   sums[tag]+=v['clicks'];counts[tag]+=1
   extra={}
   if n=='09':
    start,end=map(date.fromisoformat,c['periods'][-1])
    extra['期間上線天數']=max(0,(end-max(start,date.fromisoformat(pub))).days+1) if pub else '不明'
   add(網址=u,分類=tag,點擊=v['clicks'],發布日=pub,命中=' / '.join(hits),**extra)
  if n=='08':
   for k in (10,20,50):
    z=sum(sorted(sums.values(),reverse=True)[:k]);add(網址='前 '+str(k)+' 頁',分類='有效頁數 '+str(min(k,len(a))),點擊=z,清單總計=total,占比百分比=ratio(z,total))
  else:
   for tag,z in sums.items():add(網址='小計',分類=tag,點擊=z,頁數=counts[tag])
 elif n in ['11','12','13','15','16']:
  a=table('query');b=table('query','before') if n in ['15','16'] else {}
  for q,v in sorted(a.items(),key=lambda kv:-kv[1]['impressions']):
   p=v.get('position','');i=v['impressions'];x=v['clicks'];old=b.get(q,{}).get('impressions');delta=i-old if old!=None else ''
   if n in ['11','12']:check(p!='','缺平均排名 '+q)
   if n=='11' and not (11<=p<=20 and i>=c['min_impressions']):continue
   if n=='12' and not (4<=p<=10 and i>=c['min_impressions']):continue
   if n=='13' and (x or i<c['min_impressions']):continue
   if n=='15' and q in b:continue
   if n=='16' and (old==None or (old and (delta<c['min_gain'] or delta<=c['growth']*old))):continue
   add(查詢=q,曝光=i,點擊=x,平均排名=p,前曝光=old if old!=None else '',增加=delta,增幅百分比=ratio(delta,old) if old else '',狀態='前期零，另列' if n=='16' and old==0 else '符合')
  if not omit_extra and n in ['11','12'] and (d/'after_pairs.csv').exists():
   targets=rows('after_pairs','query page impressions')
   for r in res:r['可見對應頁']=' | '.join(v['page'] for v in sorted(targets,key=lambda x:-x['impressions']) if v['query']==r['查詢']) or '明細未含此詞'
 elif n=='03':
  a,b=table('page'),table('page','before')
  for u in sorted(a.keys()|b.keys()):
   if u not in a or u not in b:add(網址=u,狀態='僅單期');continue
   x,y=b[u]['clicks'],a[u]['clicks']
   add(網址=u,前期=x,本期=y,跌幅百分比=ratio(x-y,x),狀態='基期不足' if not x or x<c['min_clicks'] else '警報' if round(x-y-c['drop']*x,10)>0 else '未觸發')
 elif n in ['27','28','29']:
  times=['older','before','after'] if n=='29' else ['before','after']
  data=[index(rows(t+'_pairs','page query position impressions'),'page query') for t in times]
  targets=index(rows('targets','page query'),'page query')
  check(targets,'請填入追蹤清單')
  for k in targets:
   p=[z.get(k,{}).get('position','') for z in data];x,y=p[-2:];ok=all(p)
   status='缺值待查' if not ok else '可比較' if n=='27' else ('警報' if x<=10<y else '未觸發') if n=='28' else ('連續下降' if p[0]<x<y else '未連降')
   add(網址=k[0],查詢=k[1],各期排名=' → '.join(str(v or '?') for v in p),前期=x,本期=y,排名差=round(y-x,4) if x and y else '',各期曝光=' → '.join(str(z.get(k,{}).get('impressions','?')) for z in data),狀態=status)
  if not omit_extra and n=='27' and all((d/(t+'_query.csv')).exists() for t in times):
   tables=[table('query',t) for t in times]
   for r in res:r['全站同詞排名']=' → '.join(str(tab.get(r['查詢'],{}).get('position','') or '?') for tab in tables)
 elif n=='48':
  for t in ('before','after'):
   a=single(t+'_ai');add(範圍='generativeAi',期間=t,曝光=a['impressions'],點擊=a['clicks'],點擊率百分比=ratio(a['clicks'],a['impressions']))
 elif n=='33':
  a=index(rows('inspection','page verdict coverage lastcrawl canonical error'),'page')
  for (u,) in index(rows('urls','page'),'page'):
   r=a.get((u,),{});add(網址=u,判定=r.get('verdict','') or '未取得',索引紀錄=r.get('coverage',''),上次抓取=r.get('lastcrawl',''),標準網址=r.get('canonical',''),錯誤=r.get('error','未查'))
 elif n in ['31','34']:
  data=index(rows('http','page status final_url error'),'page')
  refs=rows('links','source target anchor area') if n=='31' else [{'target':u} for (u,) in index(rows('urls','page'),'page')]
  for ref in refs:
   u=urldefrag(ref['target'])[0];v=data.get((u,),{});st=v.get('status','');err=v.get('error','未測')
   tag=checks.http_tag(v)
   add(來源=ref.get('source',''),錨文字=ref.get('anchor',''),位置=ref.get('area',''),網址=u,首次回應=st,狀態=tag,目的地=v.get('final_url',''),最終回應=v.get('final_status',st),錯誤=err)
  for tag,z in Counter(r['狀態'] for r in res).items():add(網址='小計',狀態=tag,筆數=z)
 elif n=='37':
  for a in rows('render','page raw_title js_title raw_text js_text raw_links js_links'):
   x,y=[set(json.loads(a[t+'_links'])) for t in ['raw','js']]
   add(網址=a['page'],原標題=a['raw_title'],渲染標題=a['js_title'],原字數=len(a['raw_text']),渲染字數=len(a['js_text']),文字改變=a['raw_text']!=a['js_text'],新增=' | '.join(sorted(y-x)),移除=' | '.join(sorted(x-y)))
 elif n=='38':
  urls=index(rows('urls','page'),'page');home=c['home'];graph=defaultdict(set);incoming=defaultdict(set);body=defaultdict(set);areas=defaultdict(set)
  for a in rows('links','source target anchor area'):
   u,v=[urldefrag(a[k])[0] for k in ('source','target')]
   if not u or not v or u==v:continue
   graph[u].add(v);incoming[v].add(u);areas[v].add(a['area'])
   if a['area']=='article':body[v].add(u)
  dist={home:0};q=[home]
  for u in q:
   for v in graph[u]:
    if v not in dist:dist[v]=dist[u]+1;q.append(v)
  for (u,) in urls:
   tag='首頁' if u==home else '零連入候選' if not incoming[u] else '首頁走不到' if u not in dist else '僅模板' if areas[u]<=set(['nav','footer','header','aside']) else '可抵達'
   add(網址=u,連入來源頁數=len(incoming[u]),正文來源頁數=len(body[u]),首頁距離=dist.get(u,'未抵達'),首頁可達='是' if u in dist else '否',狀態=tag,來源=' | '.join(sorted(incoming[u])))
 elif n=='45':
  a=rows('meta','page title description')
  for k in ['title','description']:
   freq=Counter(v[k] for v in a)
   for v in a:
    s=v[k];flags=[]
    if not s:flags.append('缺漏')
    if s and freq[s]>1:flags.append('重複')
    if len(s)>c[k+'_limit']:flags.append('超長')
    add(網址=v['page'],欄位=k,內容=s,字數=len(s),狀態='、'.join(flags) or '通過')
 if n in ('33','34','38'):check(res,'清單沒有資料')
 return res

def safe(x):
 return "'"+x if isinstance(x,str) and x.lstrip().startswith(('=','+','-','@','\t','\r')) else x
def export(out,c,results,excel,log,partial):
 tables={**results,**{'partial_'+n:v for n,v in partial.items()}}
 titles={**TITLES,**{'partial_'+n:'部分成果 · '+TITLES[n] for n in partial}}
 esc=lambda v:html.escape(str(v))
 parts=['''<!doctype html><html lang="zh-Hant"><meta charset=utf-8><meta name="viewport" content="width=device-width,initial-scale=1"><title>Proof-First SEO 檢測結果</title><style>body{overflow-wrap:anywhere;font:16px/1.6 system-ui,sans-serif;margin:3vw;color:#122757}section{overflow:auto;max-height:65vh}table{border-collapse:collapse;width:100%}td,th{padding:9px 12px;border-bottom:1px solid #dae6ef;text-align:left;white-space:nowrap}th{position:sticky;top:0;background:#122757;color:white}tr:nth-child(even){background:#edf7fc}a{color:#125783;display:inline-block;margin:5px 12px 5px 0}h2{border-left:5px solid #2ea9df;padding-left:12px}pre{white-space:pre-wrap}</style><h1>Proof-First SEO 檢測結果</h1>''',
 '<p>'+esc(c.get('property',''))+'　'+esc(c.get('periods',[]))+'</p><p>比較只涵蓋輸入明細。缺列不補零，網站結果只涵蓋取得的頁面。排名差為本期減前期，正值表示退步。百分比欄的 2 代表 2%。</p>',
 '<details><summary>輸入條件與資料限制</summary><pre>'+esc(json.dumps(c,ensure_ascii=False,indent=2))+'</pre></details>']
 if c.get('warnings') or c.get('coverage'):
  parts+=['<p><b>資料範圍</b> '+esc(c.get('coverage',''))+' '+esc(' / '.join(c.get('warnings',[])[:8]))+'</p>']
 info=['<h2>資料檢查</h2><a href="evidence.csv">完整檢查紀錄 CSV</a>']
 for n,r in log.items():
  if r['執行']!='已計算':
   info.append('<details open><summary><b>'+esc(n+' '+r['檢測']+' ｜ '+r['執行']+' · '+r['狀態'])+'</b></summary>'+''.join('<div>'+esc(k)+'　'+esc(r[k])+'</div>' for k in ('本次成果','已取得','證據與缺口','不能回答','補齊方式','選用補充') if r[k])+'</details>')
   if n not in results:
    name='required_'+n+'.csv'
    with (out/name).open('x',encoding='utf-8-sig',newline='') as f:
     w=csv.writer(f);w.writerow(['完整檢測輸入','範例欄位（依檢測使用）'])
     w.writerow(['config.json','請依資料欄位.md 使用實際設定'])
     for k in checks.needs(n)+(['scope'] if n in ('03','15','28','29') else []):
      with (ROOT/'demo'/(k+'.csv')).open(encoding='utf-8-sig') as src:
       w.writerow([k+'.csv',src.readline().strip()])
    info.append('<a href="'+name+'">'+n+' 完整輸入與欄位</a>')
    if n in partial:info.append('<a href="#spartial_'+n+'">'+n+' 查看已整理的資料</a>')
 parts[1:1]=info
 parts+=['<a href="#s'+n+'">'+n+' '+esc(titles[n])+'</a>' for n in tables]
 if excel:
  import openpyxl as xl
  from openpyxl.styles import PatternFill,Font
  from openpyxl.utils import get_column_letter as col
  book=xl.Workbook();book.remove(book.active)
 records_log=list(log.values())
 with (out/'evidence.csv').open('x',encoding='utf-8-sig',newline='') as f:
  writer=csv.writer(f);writer.writerow(records_log[0])
  for rec in records_log:writer.writerow([safe(v) for v in rec.values()])
 if excel:
  guard=book.create_sheet('資料檢查');guard.append(list(records_log[0]))
  for rec in records_log:guard.append([safe(v) for v in rec.values()])
  guard.freeze_panes='C2'
  for j,w in enumerate([9,34,16,14,55,65,48,44,85,75],1):guard.column_dimensions[col(j)].width=w
 for n,records in tables.items():
  parts+=['<h2 id="s'+n+'">'+n+'　'+esc(titles[n])+'</h2>']
  a=records or [{'結果':'未找到符合條件的列，請對照輸入範圍'}];keys=list(dict.fromkeys(k for r in a for k in r))
  values=[[safe(r.get(k,'')) for k in keys] for r in a]
  with (out/(n+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
   w=csv.writer(f);w.writerow(keys);w.writerows(values)
  parts+=['<section><table><thead><tr>'+''.join('<th>'+esc(k)+'</th>' for k in keys)+'</tr></thead><tbody>']
  for row in values[:500]:parts+=['<tr>'+''.join('<td>'+esc(v)+'</td>' for v in row)+'</tr>']
  parts+=['</tbody></table></section><a href="'+n+'.csv">完整 CSV（'+str(len(records))+' 列，網頁最多顯示 500 列）</a> <a href="#">回目錄</a>']
  if excel:
   ws=book.create_sheet((n+' '+titles[n])[:31]);ws.append(keys)
   for j,row in enumerate(values,2):
    ws.append(row)
    for label,x,y,op in [('差額','前期','本期','-'),('排名差','前期','本期','-'),('增加','前曝光','曝光','-'),('點擊率百分比','曝光','點擊','/'),('跌幅百分比','前期','本期','drop'),('增幅百分比','前曝光','增加','/'),('占比百分比','清單總計','點擊','/'),('前CTR百分比','前曝光','前期','/'),('後CTR百分比','後曝光','本期','/')]:
     if {label,x,y}<=set(keys) and all(isinstance(row[keys.index(k)],(int,float)) for k in [x,y,label]):
      ref=lambda k:col(keys.index(k)+1)+str(j)
      X,Y=ref(x),ref(y);expr=Y+'-'+X if op=='-' else f'({X}-{Y})/{X}*100' if op=='drop' else f'{Y}/{X}*100'
      ws[ref(label)]='=ROUND('+expr+(','+('4' if op=='-' else '3')+')')
   ws.freeze_panes='B2';ws.auto_filter.ref=ws.dimensions
   for j,cell0 in enumerate(ws[1],1):
    cell0.fill=PatternFill('solid',fgColor='122757');cell0.font=Font(bold=True,color='FFFFFF')
    ws.column_dimensions[col(j)].width=min(65,max(16,2*max(len(str(v[j-1])) for v in [keys]+values[:100])+3))
 if excel:book.save(out/'report.xlsx')
 (out/'report.html').write_text('\n'.join(parts),encoding='utf8')
 (out/'results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf8')
def main():
 p=argparse.ArgumentParser()
 p.add_argument('--data',type=Path,default=ROOT/'demo');p.add_argument('--only',default='all');p.add_argument('--out',type=Path)
 p.add_argument('--xlsx',action='store_true');p.add_argument('--verify',action='store_true');p.add_argument('--watch',type=Path)
 a=p.parse_args();d=a.data
 err=''
 try:
  cfg=json.loads((d/'config.json').read_text(encoding='utf-8-sig'))
  check(isinstance(cfg,dict),'設定必須是物件')
 except (ValueError,OSError) as e:cfg={};err='無法讀取 config.json，請用 prepare.py 建立設定。'+str(e)
 ns=sorted(TITLES) if a.only=='all' else GROUPS.get(a.only,a.only).replace(',',' ').split()
 check(ns and set(ns)<=set(TITLES),'--only 請用兩位編號或群組代號')
 if not a.verify and d.resolve()!= (ROOT/'demo').resolve() and cfg.get('property')=='https://demo.example/':
  print('目前使用練習網站設定，請勿當作正式成效。')
 partial={}
 results,log=evidence.assess(d,cfg,list(dict.fromkeys(ns)),TITLES,read,run,err,partial)
 stopped=set(ns)-results.keys()
 if stopped:print('未完成項目',','.join(sorted(stopped)),'完整判斷仍需補件，請查看已完成的部分與欄位清單。',flush=True)
 if a.verify:
  expected=json.loads((ROOT/'answers'/'expected.json').read_text(encoding='utf-8-sig'))
  for n in results:check(results[n]==expected[n],'範例答案不符 '+n)
  if not stopped:print('PASS',len(ns),'checks')
 out=a.out or Path.cwd()/('report_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
 out.mkdir(parents=True,exist_ok=False)
 (out/'evidence.json').write_text(json.dumps(log,ensure_ascii=False,indent=2),encoding='utf8')
 if partial:(out/'partial.json').write_text(json.dumps(partial,ensure_ascii=False,indent=2),encoding='utf8')
 export(out,cfg,results,a.xlsx,log,partial)
 sources={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in d.iterdir() if p.is_file() and p.name in {'config.json','sources.json','scope.csv','before_pairs.csv','after_pairs.csv','before_query.csv','after_query.csv'}|{f+'.csv' for n in ns for f in checks.needs(n)}} if d.is_dir() else {}
 (out/'inputs.json').write_text(json.dumps({'config':cfg,'files':sources},ensure_ascii=False,indent=2),encoding='utf8')
 if a.watch:
  a.watch.mkdir(exist_ok=True,parents=True);alerts=[]
  for n in ('03','28'):
   for r in results.get(n,[]):
    if r['狀態']!='警報':continue
    key=hashlib.sha256(json.dumps([n,cfg['property'],cfg['periods'][-2:],cfg['country'],cfg['device'],r['網址'],r.get('查詢'),cfg.get('drop'),cfg.get('min_clicks')]).encode()).hexdigest()
    try:
     with (a.watch/(key+'.json')).open('x',encoding='utf8') as f:json.dump(r,f,ensure_ascii=False)
    except FileExistsError:continue
    alerts.append(n+' '+json.dumps(r,ensure_ascii=False))
  note='\n'.join(alerts) or '本次無新增警報'
  if any(log[k]['執行']!='已計算' for k in log if k in ['03','28']):note='部分監測未能確認，請查看 evidence.csv。\n'+'\n'.join(alerts)
  (out/'alerts.txt').write_text(note,encoding='utf8');print(note)
 print('資料檢查紀錄', (out/'evidence.csv').resolve())
 print('已計算',len(results),'項，部分完成',len(partial),'項，待補件',len(stopped)-len(partial),'項', (out/'report.html').resolve())
 if stopped:sys.exit(2)
if __name__=='__main__':
 try:main()
 except (OSError,ValueError,KeyError,ImportError) as e:sys.exit('未完成，請檢查輸入或套件：'+str(e))

