"""Pure checks on explicit evidence. Missing rows are never treated as zero."""
import csv, json, re, math
from collections import Counter, defaultdict, deque
from datetime import date,timedelta
from urllib.parse import urldefrag

GROUPS={'quality':'51 52 53 54 55 56 57 58','mapping':'59 60 61 62 63 64',
        'links':'65 66 67 68 69 70 71 72 73 74','review':'75 76 77 78 79 80'}
# ID | question | evidence files | method and boundary | offline oracle
CATALOG="""51|GSC 日期與回傳範圍|daily scope|逐日核對期間與回傳截斷標記。缺日不可補成零。|兩期各 7 天，兩期未標示截斷。
52|前後期比較條件|scope|比對網站、天數、國家、裝置、類型與額外篩選。條件不一致即停止跨期比較。|兩期條件相同。
53|查詢明細缺口|*_query *_total|用報表總計減可見查詢點擊，列差額與占比。差額不歸入非品牌詞。|前期差 50 次、本期差 30 次。
54|數據異常與重複列|after_query|按行號檢查查詢是否重複、計數是否合法及排名是否缺漏。標出待核對列。|5 列，未發現欄位異常。
55|增幅與實際增加量|*_query|分別按點擊增量和增幅排名，零基期不計百分比。|收納箱增加 10 次，增幅 8.333%。
56|小樣本警示|after_query|列出曝光低於 min_impressions 的詞。門檻只用於篩選，無法代表統計顯著性。|衣物分類曝光 350，低於 500。
57|排名可比性檢查|scope targets *_pairs|核對相同市場、頁面、查詢與有效平均排名。單期缺值標成不可比。|2 組可比。
58|報告算式驗算|claims|重算差額、占比與增幅，按指定小數位比對聲稱值。分母為零時不推算。|3 條算式中 1 條有誤。
59|同詞流量承接檢查|*_pairs *_query|核對同詞各頁增減和全站同詞總差，保留未配對列。不能追蹤個人點擊移動。|收納教學原頁少 20，全站同詞少 20。
60|一詞多頁檢查|after_pairs|按查詢計算有曝光的不同網址，保留網址證據。多頁出現不能證明互搶。|2 詞各有 1 個可見頁面。
61|目標頁與曝光頁比對|targets after_pairs|列出曝光最高的所有並列網址及目標頁，差異只能交由站主確認。|2 組主要曝光頁符合目標。
62|主要曝光頁面切換|daily_pairs|比較相鄰日期的唯一最高曝光頁。並列、缺日和無曝光均中斷比較。|收納教學連續三天由 A 換至 B，切換 1 次。
63|單頁與全站排名交叉檢查|targets *_query *_pairs|並列同一查詢在單頁及全站的平均排名差。兩種範圍分開解讀。|收納箱單頁退 1 名，全站持平。
64|核心詞與全文流量拆解|targets *_page *_pairs|按頁拆出指定核心詞、其他可見詞及頁面總計差額。核心詞缺列時停止拆分。|教學頁本期 140 次，核心詞 55，其餘未列 85。
65|首頁點擊深度|urls links|從 home 沿連結找最短路徑，不用網站地圖當入口。未抵達只限已提供的圖。|商品頁深度 2，3 頁未抵達。
66|正文與模板連入|urls links|分開計算正文、選單、頁首、頁尾、側欄及未知位置的來源頁數。|教學頁只有選單來源 1 頁。
67|錨文字分布|links|列出每個目的網址、錨文字、次數和不同來源數。|共 5 組文字與目標。
68|文章自連檢查|links|去掉片段後比較來源與目的。分開標記頁內跳轉，不自動移除。|沒有自連。
69|重複內連檢查|links|以來源、目的分組列出重複次數和位置。重複不一定需要移除。|沒有重複連結。
70|轉址後失效檢查|http|比對首次和最終狀態碼，未取得終點時列待查，不把轉址當成功。|/old 經 301 到 /missing，最終 404。
71|Canonical 三方核對|index_rules inspection|逐頁比較預期、宣告及 Google 選定網址，宣告多筆及未取得分開列。|舊文缺 Google 選定值，專題一宣告不符。
72|Noindex 指令檢查|index_rules|比較預定收錄與 robots、Googlebot、HTTP 指令。保留指令原值供人工核對。|舊文標有 noindex，與預期衝突。
73|內連機會搜尋|articles anchors links|搜尋正文原句，排除目標頁自己、已有目標連結及只有已連結文字的位置。|教學頁有「租屋整理」未連到舊文章。
74|圖片回應與載入|images|比對圖片 URL、HTTP 狀態與瀏覽器載入紀錄。無瀏覽器證據時不可宣稱正常。|1 張載入，1 張 404。
75|改稿遺漏檢查|drafts|逐頁比對前後兩版 HTML 的標題、圖片、超連結和表格，重複元素按次計。|少 1 張圖和 1 個連結。
76|文章數字與來源核對|facts|在相同項目下核對來源值、年份、單位與稿件值，保留來源位置。|價格相符，重量數字不符。
77|商品推薦完整性|products|核對 expected_products、唯一型號、商品名、售價與網址欄位。只驗欄位，不保證商品可買。|預期 2 款，有 1 款資料完整。
78|修改範圍檢查|edits|逐一比對物件 ID、欄位、核准值和修改前後值，標記範圍外差異。|標題符合核准，網址變更未核准。
79|發布後內容讀回|readback|比對核准稿與公開快照，保留網址與擷取時間。未讀回不得當成相符。|標題相符，正文不符。
80|修改前後成效驗收|impact_scope changes impact_*_pairs|核對修改時間和兩側比較期，重算同詞同頁點擊與排名。排除修改日，不推定因果。|教學頁少 20 次、退 3 名。""".splitlines()
SPEC={v[0]:v[1:] for v in (r.split('|') for r in CATALOG)}
NEED=dict(zip('01 03 05 06 07 08 09 11 12 13 15 16 27 28 29 31 33 34 37 38 45 48'.split(),
['*_total *_page *_query *_device','*_page','*_total *_country','after_query after_total','after_page','after_page','after_page published','after_query','after_query','after_query','*_query','*_query','targets *_pairs','targets *_pairs','targets *_pairs older_pairs','links http','urls inspection','urls http','render','urls links','meta','*_ai']))
NEED.update({n:v[1] for n,v in SPEC.items()})
def needs(n):
 return [f.replace('*',p) for f in NEED[n].split() for p in (['before','after'] if '*' in f else [''])]
def require(ok,msg):
 if not ok:raise ValueError(msg)
def num(x):
 v=float(x);require(math.isfinite(v),'非有限數字');return v
def dates(a,b):
 a,b=map(date.fromisoformat,(a,b))
 require(0<=(b-a).days<=3660,'日期順序或範圍異常')
 return [(a+timedelta(days=j)).isoformat() for j in range((b-a).days+1)]
def scope(read):
 a=read('scope','period start end property country device search_type filters truncated')
 t={r['period']:r for r in a}
 require(len(a)==2 and set(t)=={'before','after'},'scope 需唯一的 before 和 after')
 x,y=t['before'],t['after']
 for r in a:
  require(all(r.values()) and r['truncated'] in ['yes','no','unknown'],'scope 缺條件或截斷狀態，無篩選填 ALL')
  r['days']=len(dates(r['start'],r['end']))
 diff=[k for k in ['days','property','country','device','search_type','filters'] if x[k]!=y[k]]
 if x['end']>=y['start']:diff.append('重疊或逆序')
 return t,diff
def http_tag(r):
 st=r.get('status','');last=r.get('final_status','')
 if r.get('error') or not st:return '待查'
 if st.startswith('3'):
  if last in ('404','410'):return '轉址後失效'
  return '轉址' if last.startswith('2') else '轉址待查'
 return '正常' if st.startswith('2') else '失效候選' if st in ('404','410') else '待查'
def analysis(n,c,read,index,ratio):
 out=[]
 def add(**a):out.append(a)
 def get(file,cols):
  rows=read(file,cols)
  require(rows,file+' 為空')
  return rows
 def both(s,k):
  return [index(get(p+'_'+s,k+' clicks impressions'),k) for p in ('before','after')]
 def val(a,k,f='clicks'):return a.get(k,{}).get(f,'')
 def delta(a,b):return round(b-a,5) if '' not in (a,b) else '缺值待查'
 if n in ['51','52']:
  t,diff=scope(get)
  if n=='52':
   for k in ['start','end','days','property','country','device','search_type','filters']:
    add(條件=k,前期=t['before'][k],本期=t['after'][k],狀態='不可比' if k in diff or (k in ('start','end') and '重疊或逆序' in diff) else '已核對')
  else:
   daily=index(get('daily','date clicks impressions'),'date')
   for p,r in t.items():
    absent=[day for day in dates(r['start'],r['end']) if (day,) not in daily]
    add(期間=p,應有天數=r['days'],缺日數=len(absent),缺日='、'.join(absent),截斷=r['truncated'],狀態='範圍待查' if absent or r['truncated']!='no' else '日期齊全')
 elif n=='53':
  for p in ['before','after']:
   a=get(p+'_total','clicks');require(len(a)==1,'總計應僅一列')
   x=a[0]['clicks'];y=sum(v['clicks'] for v in index(get(p+'_query','query clicks'),'query').values())
   add(期間=p,總計=x,可見查詢=y,差額=x-y,差額百分比=ratio(x-y,x))
 elif n=='54':
  a=get('after_query','query clicks impressions position');freq=Counter(r['query'] for r in a)
  for j,r in enumerate(a,2):
   flags=[]
   if not r['query']:flags.append('空查詢')
   if freq[r['query']]>1:flags.append('重複')
   for k in ['clicks','impressions','position']:
    try:
     v=num(r[k]);require(v>=1 if k=='position' else v>=0 and v.is_integer(),k)
    except ValueError:flags.append(k)
   add(行號=j,查詢=r['query'],狀態='、'.join(flags) or '未見異常')
 elif n=='55':
  a,b=both('query','query')
  for k in sorted(a.keys()|b.keys()):
   x,y=val(a,k),val(b,k)
   add(查詢=k[0],前期=x,本期=y,增量=delta(x,y),增幅百分比=ratio(y-x,x) if x and y!='' else '不可算')
  for col in ['增量','增幅百分比']:
   vals=sorted({v[col] for v in out if not isinstance(v[col],str)},reverse=True)
   ranks={v:i for i,v in enumerate(vals,1)}
   for v in out:v[col+'排名']=ranks.get(v[col],'')
 elif n=='56':
  for r in get('after_query','query impressions'):
   if r['impressions']<c['min_impressions']:add(查詢=r['query'],曝光=r['impressions'],門檻=c['min_impressions'])
 elif n=='58':
  for r in get('claims','item operation a b reported decimals'):
   x,y=num(r['a']),num(r['b']);op=r['operation'];dec=int(r['decimals']);require(0<=dec<=8,'小數位 0～8')
   v={'delta':y-x,'percent':x/y*100 if y else None,'growth':(y-x)/x*100 if x else None}[op]
   add(項目=r['item'],算式=op,A=x,B=y,報告值=r['reported'],重算=round(v,dec) if v!=None else '不可算',狀態='分母為零' if v==None else '相符' if round(v,dec)==num(r['reported']) else '不符')
 elif n in ['57','59','63','64','80']:
  if n=='80':
   a,b=[index(get('impact_'+p+'_pairs','page query clicks impressions position'),'page query') for p in ['before','after']]
  else:a,b=both('pairs','page query')
  if n in ['59','63']:u,v=both('query','query')
  if n=='59':
   for k in sorted(a.keys()|b.keys()):
    page,q=k;x,y=val(a,k),val(b,k);m,l=val(u,(q,)),val(v,(q,))
    add(詞=q,頁面=page,前期=x,本期=y,頁面差=delta(x,y),全站同詞前期=m,全站同詞本期=l,全站差勿累加=delta(m,l))
  else:
   if n=='80':
    ts=index(get('changes','page query changed'),'page query');t,diff=scope(lambda f,cols:get('impact_scope',cols));require(not diff and all(r['truncated']=='no' and r['end']<date.today().isoformat() for r in t.values()),'回測條件不同、日期未結束或資料有截斷')
   else:ts=index(get('targets','page query'),'page query')
   if n=='64':
    pages=both('page','page')
    require(len({k[0] for k in ts})==len(ts),'每頁需明確指定一個核心詞')
   for k,r in ts.items():
    p,q=k;x,y=val(a,k,'position'),val(b,k,'position')
    if n=='57':add(頁面=p,詞=q,前期=x,本期=y,狀態='可比' if x and y else '缺值待查')
    if n=='63':
     m,l=val(u,(q,),'position'),val(v,(q,),'position')
     add(頁面=p,詞=q,頁面前期=x,頁面本期=y,頁面差=delta(x,y),全站前期=m,全站本期=l,全站差=delta(m,l))
    if n=='64':
     for period,z,pg in zip(['before','after'],[a,b],pages):
      total=val(pg,(p,));core=val(z,k);other=sum(r['clicks'] for key,r in z.items() if key[0]==p and key!=k)
      add(頁面=p,詞=q,期間=period,總計=total,核心詞=core,其他可見=other,未列差額=total-core-other if '' not in (total,core) else '缺值待查')
    if n=='80':
     require(all(t[p][f]==c.get(f) for p in t for f in ['property','country','device','search_type']),'回測網站或篩選與 config 不符')
     day=date.fromisoformat(r['changed']).isoformat()
     require(t['before']['end']<day<t['after']['start'],'比較期間必須避開修改日，保留修改前後兩段資料')
     m,l=val(a,k),val(b,k)
     add(頁面=p,詞=q,修改日=day,前點擊=m,後點擊=l,點擊差=delta(m,l),前排名=x,後排名=y,排名差=delta(x,y),限制='僅時間對照，成因未定')
 elif n in ['60','61','62']:
  buckets=defaultdict(dict)
  for r in get('daily_pairs' if n=='62' else 'after_pairs',('date ' if n=='62' else '')+'page query impressions'):
   k=r['query'],r.get('date','')
   require(r['page'] and k[0] and r['page'] not in buckets[k],'詞頁組合重複或空白')
   buckets[k][r['page']]=r['impressions']
  def leaders(d):
   best=max(d.values(),default=0)
   return sorted(p for p,v in d.items() if v>0 and v==best)
  if n=='60':
   for (q,_),b in buckets.items():
    pages=sorted(k for k,v in b.items() if v);add(詞=q,頁數=len(pages),網址=' | '.join(pages))
  if n=='61':
   for p,q in index(get('targets','page query'),'page query'):
    top=leaders(buckets[q,'']);add(詞=q,目標=p,主要曝光頁=' | '.join(top),狀態='缺值待查' if not top else '並列' if len(top)>1 else '符合' if p in top else '不同')
  if n=='62':
   prev={}
   for (q,s),b in sorted(buckets.items()):
    day=date.fromisoformat(s);top=leaders(b);old=prev.get(q)
    ok=old and old[0]+timedelta(days=1)==day and len(old[1])==len(top)==1
    add(詞=q,日期=s,主要曝光頁=' | '.join(top),狀態=('切換' if top!=old[1] else '未切換') if ok else '無連續可比值')
    prev[q]=day,top
 elif n in ['65','66','67','68','69','73']:
  links=get('links','source target anchor area')
  graph=defaultdict(set);areas=defaultdict(lambda:defaultdict(set));counts=Counter();anchors=Counter();sources=defaultdict(set);places=defaultdict(list)
  for r in links:
   u,v=[urldefrag(r[k])[0] for k in ['source','target']];require(u and v,'連結缺來源或目的')
   counts[u,v]+=1;anchors[v,r['anchor']]+=1;sources[v,r['anchor']].add(u);places[u,v].append(r['area'])
   if u==v:
    if n=='68':add(來源=u,目的=r['target'],錨文字=r['anchor'],狀態='頁內跳轉' if '#' in r['target'] else '自連')
   else:graph[u].add(v);areas[v][r['area']].add(u)
  if n=='65':
   home=c['home'];require(home,'未指定首頁');dist={home:0};parent={};todo=deque([home])
   while todo:
    u=todo.popleft()
    for v in sorted(graph[u]):
     if v not in dist:dist[v]=dist[u]+1;parent[v]=u;todo.append(v)
   for u, in index(get('urls','page'),'page'):
    path=[u]
    while path[-1] in parent:path.append(parent[path[-1]])
    add(網址=u,深度=dist.get(u,'未抵達'),路徑=' → '.join(reversed(path)) if u in dist else '')
  if n=='66':
   for u, in index(get('urls','page'),'page'):
    pos=areas[u];known=['article','nav','header','footer','aside']
    add(網址=u,**{k:len(pos[k]) for k in known},未知=len(set().union(*(v for k,v in pos.items() if k not in known))))
  if n=='67':
   for (v,s),cnt in anchors.items():add(目的=v,文字=s,次數=cnt,來源頁數=len(sources[v,s]))
  if n=='69':
   for (u,v),cnt in counts.items():
    if cnt>1:add(來源=u,目的=v,次數=cnt,位置='、'.join(places[u,v]))
  if n=='73':
   targets=get('anchors','target anchor')
   for r in get('articles','page unlinked_text'):
    u=r['page']
    for h in targets:
     v,s=h['target'],h['anchor'];require(v and s,'錨點與目標都要指定')
     for line in r['unlinked_text'].splitlines():
      if u!=v and v not in graph[u] and s in line:add(來源=u,原句=line,錨文字=s,目標=v,狀態='人工審閱')
 elif n=='70':
  for r in get('http','page status error'):
   if not r['status'] or r['error'] or r['status'].startswith('3'):add(來源=r['page'],首次=r['status'],終點=r.get('final_url',''),最終=r.get('final_status',''),路徑=r.get('path',''),狀態=http_tag(r))
 elif n in ['71','72']:
  if n=='71':ins=index(get('inspection','page canonical error'),'page')
  for r in get('index_rules','page expected declared' if n=='71' else 'page intended robots googlebot header'):
   u=r['page']
   if n=='71':
    x=r['expected'];require(x,'缺預期標準網址');g=ins.get((u,),{});actual=g.get('canonical','') if not g.get('error') else ''
    vals=[v.strip() for v in r['declared'].split('|') if v.strip()]
    add(網址=u,預期=x,宣告=r['declared'],Google=actual,宣告檢查='缺漏' if not vals else '多筆' if len(vals)>1 else '符合' if vals[0]==x else '不同',索引檢查='缺值待查' if not actual else '符合' if x==actual else '不同')
   else:
    require(r['intended'] in ['yes','no'],'收錄意圖填 yes 或 no')
    hit=any(re.search(r'\b(noindex|none)\b',r[k],re.I) for k in ['robots','googlebot','header'])
    add(**r,狀態='預定收錄但有禁止訊號，核對適用對象' if hit and r['intended']=='yes' else '未見明確衝突')
 elif n=='74':
  for r in get('images','page image status loaded'):
   ok=r['status'].startswith('2') and r['loaded']=='yes'
   add(**r,狀態='已載入' if ok else '失效候選' if r['status'] in ('404','410') else '待查')
 else:review(n,c,get,index,add)
 return out


from html.parser import HTMLParser
class Elements(HTMLParser):
 def __init__(self,s):
  super().__init__();self.items=Counter();self.open=[];self.feed(s);self.close()
  require(not self.open,'HTML 標題或表格未閉合')
 def handle_starttag(self,t,attrs):
  a=dict(attrs)
  if t in ['h1','h2','h3','h4','h5','h6','table']:self.open.append([t,''])
  if t in ['img','a']:
   key='src' if t=='img' else 'href'
   if key in a:self.items[t,a[key] or '']+=1
 def handle_data(self,s):
  for x in self.open:x[1]+=s+' '
 def handle_endtag(self,t):
  if self.open and self.open[-1][0]==t:
   _,s=self.open.pop();self.items[t,' '.join(s.split())]+=1
def review(n,c,get,index,add):
 if n=='75':
  for r in get('drafts','page before_html after_html'):
   require(all(r[k] for k in ['page','before_html','after_html']),'兩版 HTML 均需提供')
   a,b=[Elements(r[k]).items for k in ['before_html','after_html']]
   for k in sorted(a.keys()|b.keys()):
    if a[k]!=b[k]:add(頁面=r['page'],類型=k[0],內容=k[1],修改前=a[k],修改後=b[k],差額=b[k]-a[k])
 if n=='76':
  for r in get('facts','item source source_value source_year source_unit draft_value draft_year draft_unit'):
   diff=[k for k in ['value','year','unit'] if r['source_'+k]!=r['draft_'+k]]
   add(**r,狀態='缺值待查' if not all(r.values()) else '、'.join(diff) or '相符')
 if n=='77':
  a=get('products','name model price url');freq=Counter(r['model'] for r in a);good=0
  for r in a:
   issues=[k for k,v in r.items() if not v or re.fullmatch(r'商品\s*[A-Z0-9]+|待補|N/A|-',v,re.I)]
   if not re.match('https?://[^/]+',r['url']):issues.append('連結格式')
   if not re.search(r'\d',r['price']):issues.append('未標價')
   if freq[r['model']]>1:issues.append('重複型號')
   if not issues:good+=1
   add(**r,狀態='、'.join(issues) or '欄位齊全')
  require(type(c.get('expected_products')) is int and c['expected_products']>0,'config.json 缺少正整數 expected_products')
  add(預期=c['expected_products'],列數=len(a),完整款數=good,狀態='符合' if good==len(a)==c['expected_products'] else '待補')
 if n=='78':
  for k,r in index(get('edits','object field approved expected before after'),'object field').items():
   require(r['approved'] in ['yes','no'],'核准欄需 yes 或 no')
   status='未核准變更' if r['approved']=='no' and r['before']!=r['after'] else '核准值不符' if r['approved']=='yes' and r['expected']!=r['after'] else '符合'
   add(**r,狀態=status)
 if n=='79':
  for r in get('readback','page field expected observed fetched status'):
   ok=r['page'] and r['field'] and r['fetched'] and r['status']=='200' and r['expected'] and r['observed']
   add(**r,狀態='未讀回' if not ok else '相符' if r['expected']==r['observed'] else '不符')
