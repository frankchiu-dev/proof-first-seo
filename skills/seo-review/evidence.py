"""Input dependencies, hard stops and explicit boundaries for all checks."""
import json,csv,sys
from collections import Counter
from checks import needs,scope,require,SPEC
STATES={'not_connected':'工具未連接','denied':'權限不足','failed':'查詢失敗','partial':'資料不完整','ok':'已取得','zero':'已查為零'}
def advice(n):
 if n=='33':return '用已授權資源的 URL Inspection 重新查指定網址，保留失敗列。'
 if n=='48':return '匯出 GSC 生成式 AI 報表；一般搜尋不能替代，也無法推知引用網址。'
 if n in '31 34 37 38 45 65 66 67 68 69 70 71 72 73 74'.split():
  return {'37':'用 site_check.py --render 取得同頁兩版快照。','71':'比對 HTML 的 canonical 及 GSC 網址檢查紀錄。','72':'保存 HTML robots、Googlebot、HTTP 標頭與預期收錄清單。','73':'提供正文未連結文字、目標詞表與完整內連表。','74':'提供圖片回應與瀏覽器載入紀錄。'}.get(n,'用 site_check.py 或網站爬蟲匯出站內連結、網址與回應；確認抓取範圍。')
 if n in ['75','76','77','78','79']:return '依資料欄位.md 補齊兩版內容、核准清單或對應原始紀錄。'
 if n=='58':return '補上原始運算數、運算類型、報告值與小數位。'
 if n=='09':return '補上後台首次發布日期與 GSC 頁面清單。'
 if n=='80':return '提供修改日期及避開當日的前後等長 GSC 同頁同詞資料。'
 return '核對 GSC 資源、完整期間、國家及裝置，按資料欄位.md 匯出缺表。'
def notice(n,tag):
 return {'工具未連接':'啟用對應連接器，或提供同範圍手動匯出。','權限不足':'請站主管理員開放指定資源的唯讀權限。','查詢失敗':'核對原始錯誤碼與配額，確認成功後重取。'}.get(tag,'')+advice(n)
def assess(d,c,ids,titles,read,run,config_error=''):
 reports={};log={};meta={}
 try:
  if (d/'sources.json').exists():meta=json.loads((d/'sources.json').read_text(encoding='utf-8-sig'))
  require(isinstance(meta,dict),'sources.json 應為物件')
 except (ValueError,OSError) as e:config_error='來源設定無效 '+str(e);meta={}
 planned={}
 for n in ids:
  files=needs(n);missing=[];found=[];warning=[];problems=[]
  if config_error:problems.append(('資料不完整',config_error))
  if (d/'INCOMPLETE').exists():problems.append(('查詢失敗','此批取數未完成，不能用於分析'))
  for k in files:
   state=meta.get(k,'ok');label=k+'.csv';p=d/label
   if state not in ('ok','zero','partial'):
    problems.append((STATES.get(str(state),'資料不完整'),label+' '+STATES.get(str(state),'來源狀態未知')));continue
   if not p.is_file():missing.append(label);continue
   try:
    with p.open(encoding='utf-8-sig',newline='') as f:
     r=csv.reader(f);header=next(r,None);row=next(r,None)
     require(header and row,'只有表頭或空檔')
    if state=='zero':
     values=read(d,k,'clicks')
     require(values and all(x['clicks']==0 for x in values),label+' 實際點擊與 zero 宣告矛盾')
    found.append(label)
   except (OSError,csv.Error,ValueError) as e:problems.append(('資料不完整',label+' '+str(e)))
   if state=='partial':problems.append(('資料不完整',label+' 已標明只有部分資料'))
  if n in ['01','11','12','27']:
   extras={'01':['before_pairs','after_pairs'],'11':['after_pairs'],'12':['after_pairs'],'27':['before_query','after_query']}[n]
   if any(not (d/(k+'.csv')).is_file() or meta.get(k,'ok')!='ok' for k in extras):warning.append('選用的交叉比對資料未齊或狀態待查，略過延伸 '+','.join(extras))
  if missing:problems.append(('資料不完整','缺少 '+ '、'.join(missing)+'，未提供無法判定是否已串接'))
  if n in ('38','65','66','73') and (c.get('warnings') or c.get('sitemap') is False or c.get('parsed')==0):
   problems.append(('資料不完整','抓取範圍未確認，停止推論無連入或無連結'))
  if n in ('31','34','37','45','67','68','69','70','71','72','74') and c.get('warnings'):warning.append('爬取有警告，僅列已取得的紀錄')
  if not problems and any(k.startswith(('before_','after_')) for k in files) and n not in ['54','51','52']:
   if (d/'scope.csv').exists():
    try:
     require(meta.get('scope','ok')=='ok','scope 未可靠取得')
     cond(c,read,d,n,warning)
    except (ValueError,TypeError,KeyError,IndexError,OSError,csv.Error) as e:problems.append(('資料不完整',str(e)))
   elif n in ('03','28','29','15','57'):
    problems.append(('資料不完整','缺少 scope.csv，無法核對前後期條件'))
   else:warning.append('依 config.json 計算，未獨立核實匯出條件')
  planned[n]=found,warning,problems
  if problems:print(n,'停止，無法判定'+titles[n], '；'.join(i[1] for i in problems),notice(n,problems[0][0]),flush=True)
  elif warning:print(n,'資料限制','；'.join(warning),flush=True)
 for n,(found,warning,problems) in planned.items():
  pre_notified=bool(problems)
  if not problems:
   try:
    rows=run(d,c,n,omit_extra=any('交叉比對' in x for x in warning))
    if n in ['51','52','54','57']:
     if any(r.get('狀態') not in ['已核對','日期齊全','未見異常','可比'] for r in rows):warning.append('檢出資料品質問題，不延伸至修改決策')
    if n=='33':
     fails=[r for r in rows if r['錯誤'] or r['判定']=='未取得']
     if fails:
      if len(fails)==len(rows):
       tag='權限不足' if all(any(v in r['錯誤'] for v in ['401','403']) for r in fails) else '查詢失敗' if all(r['錯誤'] not in ['','未查'] for r in fails) else '資料不完整'
       problems.append((tag,'沒有可用的索引結果，'+str(len(fails))+' 筆未取得'))
      else:warning.append(str(len(fails))+' 筆未取得索引狀態，不判為未收錄')
    if n in ['01','05','06','53'] and any((r.get('項目','').startswith('總計減') and (r.get('前期') or r.get('本期'))) or (r.get('組別')=='未分類差額' and r.get('點擊')) or (n=='53' and r.get('差額')) for r in rows):warning.append('總計與明細有差額，無法分派給未列項目')
    if n=='09':
     unknown=sum(r.get('分類')=='日期不明' for r in rows)
     if unknown:warning.append(f'{unknown} 列發布日缺漏，未知頁面另列')
    if n=='62' and any(r['狀態']=='無連續可比值' for r in rows[1:]):warning.append('缺日或並列處不可推斷切換')
    pending=sum(any(str(v) in ['未讀回','缺值待查','僅單期','轉址待查','待查','明細未含此詞'] for v in r.values()) for r in rows)
    if pending:warning.append(f'{pending} 列未配對、缺值或待查，只能解讀其他已核對欄位')
    if not problems:reports[n]=rows
   except (ValueError,KeyError,TypeError,IndexError,OSError,OverflowError,csv.Error,AttributeError) as e:
    problems.append(('權限不足' if isinstance(e,PermissionError) else '資料不完整',str(e)))
  if n=='64' and n in reports and any(r['未列差額']!=0 for r in reports[n]):warning.append('有未列明細，不能歸入其他查詢')
  state=problems[0][0] if problems else '資料不完整' if warning else '已取得'
  if not problems and n in ['13','48'] and reports[n] and all(r.get('點擊')==0 for r in reports[n]) and not warning:
   state='已查為零'
  obs='；'.join([x[1] for x in problems]+warning) or ('已回傳的符合列點擊均為 0' if state=='已查為零' else '所需表與必要欄位已讀取')
  boundary='不能判定「'+titles[n]+'」' if problems else '只反映所列資料，不推論原因、未回傳的數值或改稿必要性'
  boundary+='。'+{'38':'地圖只列網址，無法證明哪些頁有連入。','01':'點擊差只能定位變化，無法證實原因。','48':'無法由一般搜尋估出 AI 點擊或引用位置。','59':'同詞不同頁的增減不能證明點擊搬家。','80':'前後差異不能證明由這次修改造成。'}.get(n,SPEC[n][2] if n in SPEC else '')
  if problems:boundary+='（此項停止，其他項目另行核對）'
  record={'編號':n,'檢測':titles[n],'狀態':state,'執行':'停止' if problems else '限縮' if warning else '已計算','已取得':'、'.join(found) or '無可用表','證據與缺口':obs,'不能回答':boundary,'補齊方式':notice(n,state) if warning or problems else '保留原始輸入可重算'}
  log[n]=record
  if (warning or problems) and not pre_notified:print(n,record['執行'],state,obs,boundary,record['補齊方式'],flush=True)
 return reports,log

def cond(c,read,d,n,warning):
 t,diff=scope(lambda name,cols:read(d,name,cols))
 require(not diff,'比較條件不同 '+','.join(diff))
 single=not any(k.startswith('before_') for k in needs(n))
 for p,span in ([('after',c['periods'][-1])] if single else zip(['before','after'],c['periods'][-2:])):
  r=t[p]
  require([r['start'],r['end']]==span and all(r[k]==c[k] for k in ['country','device','property','search_type']),'scope 與 config 不符 '+p)
  if r['truncated']!='no':
   require(n not in ['03','15','28','29','80'],'資料截斷或涵蓋不明，停止警報或跨期判斷')
   warning.append(p+' 明細未確認完整，只能說明可見列')
