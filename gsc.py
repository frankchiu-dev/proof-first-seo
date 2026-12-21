"""Optional read-only Search Console adapter with a local stdio MCP interface."""
import argparse,json,csv,time,shutil,os,sys
from urllib.parse import quote,urlsplit
from pathlib import Path
from datetime import date, timedelta
from run import read,check,validate,safe
SCOPE='https://www.googleapis.com/auth/webmasters.readonly'
def write(d,name,fields,rows):
 with (d/(name+'.csv')).open('x',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(fields.split());w.writerows(rows)
class Search:
 def __init__(self,c,session=None):
  self.c=c;self.prop=c['property']
  if session is None:
   try:import google.auth
   except ImportError:raise SystemExit('工具未連接，缺少 google-auth。請依 04_操作指令.md 安裝或改用 CSV。')
   from google.auth.transport.requests import AuthorizedSession
   try:cred,_=google.auth.default(scopes=[SCOPE])
   except google.auth.exceptions.DefaultCredentialsError:raise SystemExit('工具未連接，找不到可用的 ADC。無法查 GSC，請設定唯讀身分或提供匯出檔。')
   session=AuthorizedSession(cred)
  self.session=session
  self.base='https://www.googleapis.com/webmasters/v3/sites/'+quote(self.prop,safe='')
 def call(self,url,data=None):
  try:r=self.session.request('POST' if data else 'GET',url,json=data,timeout=45,allow_redirects=False)
  except Exception as e:
   raise ValueError('查詢失敗，沒有可分析的 GSC 回應。請核對網路及授權，不要把失敗當成零。'+type(e).__name__) from None
  if r.status_code!=200:
   label='權限不足或配額受限' if r.status_code in (401,403) else '查詢失敗'
   print(label,'HTTP',r.status_code,'無法取得該批 GSC 資料。請核對唯讀權限、資源和配額，勿以 0 代替。',file=sys.stderr)
  check(r.status_code==200,'GSC HTTP '+str(r.status_code)+'，核對站台、權限、參數與配額')
  return r.json()
 def identity(self):
  a=self.call(self.base);check(a.get('siteUrl')==self.prop and a.get('permissionLevel') in ['siteFullUser','siteOwner','siteRestrictedUser'],'站台不符或沒有讀取權限');return a
 def query(self,period,dim='',ai=False,one=False):
  check(dim in ['','query','page','country','device','page query','date'],'不支援此維度')
  check(not(ai and 'query' in dim),'AI 報表無查詢詞')
  a,b=period;body=dict(startDate=a,endDate=b,type='web',dataState='final',dimensions=dim.split(),rowLimit=100 if one else 25000)
  if ai:body['scope']='generativeAi'
  fs=[dict(dimension=k,operator='equals',expression=self.c[k]) for k in ('country','device') if self.c[k]!='ALL']
  if fs:body['dimensionFilterGroups']=[{'filters':fs}]
  rows=[]
  for j in range(5):
   body['startRow']=len(rows)
   batch=self.call(self.base+'/searchAnalytics/query',body).get('rows',[])
   for r in batch:rows.append(r.get('keys',[])+[int(r['clicks']),int(r['impressions'])]+([] if ai else [r.get('position','')]))
   if one or len(batch)<body['rowLimit']:return rows
  raise ValueError('明細達分頁上限，縮短期間')
 def inspect(self,u):
  a=urlsplit(u)
  check(a.scheme in ('https','http') and a.hostname and ((a.hostname==self.prop[10:] or a.hostname.endswith('.'+self.prop[10:])) if self.prop.startswith('sc-domain:') else u.startswith(self.prop.rstrip('/')+'/')),'網址不屬指定資源')
  r=self.call('https://searchconsole.googleapis.com/v1/urlInspection/index:inspect',dict(siteUrl=self.prop,inspectionUrl=u))
  v=r['inspectionResult']['indexStatusResult']
  return [u,v.get('verdict',''),v.get('coverageState',''),v.get('lastCrawlTime',''),v.get('googleCanonical',''),'']
def load(path):
 c=json.loads((path/'config.json').read_text(encoding='utf-8-sig'))
 check(c['search_type']=='web' and c['property']!='https://demo.example/','請指定真實 web 資源')
 return c
def pull(inp,out,mode,days=0,session=None):
 c=load(inp);s=Search(c,session);s.identity()
 if days:
  check(1<=days<=90 and mode!='inspect','視窗為 1～90 天')
  recent=s.query([(date.today()-timedelta(days=21)).isoformat(),date.today().isoformat()],'date',mode=='ai')
  check(recent,'無可用完整日期')
  end=date.fromisoformat(max(v[0] for v in recent))
  check((date.today()-end).days<=7,'最新資料超過七天，暫停自動比較')
  c['periods']=[[(end-timedelta(days=(j+1)*days-1)).isoformat(),(end-timedelta(days=j*days)).isoformat()] for j in [2,1,0]]
  c['final']=True
 if mode!='inspect':validate(c,3 if mode=='monitor' else 2)
 out.mkdir(parents=True,exist_ok=False);flag=out/'INCOMPLETE';flag.touch()
 for nm in ['published','targets','urls']:
  p=inp/(nm+'.csv')
  if p.exists():shutil.copyfile(p,out/p.name)
 c['coverage']='Google 僅回傳部分明細；未顯示列不補零'
 (out/'config.json').write_text(json.dumps(c,ensure_ascii=False,indent=2),encoding='utf8')
 if mode!='inspect':
  write(out,'scope','period start end property country device search_type filters truncated',[[p,*span,c['property'],c['country'],c['device'],c['search_type'],'ALL','no'] for p,span in zip(['before','after'],c['periods'][-2:])])
 if mode=='inspect':
  urls=list(dict.fromkeys(r['page'] for r in read(inp,'urls','page')))
  check(0<len(urls)<=100,'此工具每批限 1～100 筆')
  rr=[]
  for u in urls:
   try:rr.append(s.inspect(u))
   except (KeyError,ValueError) as e:rr.append([u,'','','','',str(e)])
   time.sleep(.2)
  write(out,'inspection','page verdict coverage lastcrawl canonical error',rr)
 else:
  for t,period in zip(['older','before','after'][-len(c['periods'][-3:]):],c['periods'][-3:]):
   if t=='older' and mode!='monitor':continue
   dims=['page query'] if mode=='monitor' else [''] if mode=='ai' else ['','page','query','country','device','page query']
   if mode=='monitor' and t!='older':dims.extend(['page','query'])
   dates=s.query(period,'date',mode=='ai')
   check(dates and max(v[0] for v in dates)==period[1],t+' 缺最後一天已結算資料，請調整日期或檢查曝光')
   for dim in dims:
    a=s.query(period,dim,mode=='ai');key='ai' if mode=='ai' else 'pairs' if dim=='page query' else dim or 'total'
    check(a,t+' '+key+' 無可用資料')
    write(out,t+'_'+key,dim+' clicks impressions'+('' if mode=='ai' else ' position'),a)
 flag.unlink()
def serve(inp):
 from mcp.server.fastmcp import FastMCP
 app=FastMCP('SEO Read Only')
 @app.tool()
 def property_status()->dict:
  """Check the single configured Search Console property and permission level."""
  return Search(load(inp)).identity()
 @app.tool()
 def search_summary(period:str='after',dimension:str='page',ai:bool=False)->dict:
  """Preview at most 100 GSC rows, never use as complete site data. Period before/after."""
  c=load(inp);validate(c);p=c['periods'][{'before':-2,'after':-1}[period]]
  return dict(property=c['property'],dates=p,preview_only=True,columns=dimension.split()+['clicks','impressions']+([] if ai else ['position']),rows=Search(c).query(p,dimension,ai,True))
 @app.tool()
 def check_url(url:str)->list:
  """Inspect one allowlisted URL using Google's stored index result."""
  check(url in {a['page'] for a in read(inp,'urls','page')},'請加入 urls.csv')
  return Search(load(inp)).inspect(url)
 app.run(transport='stdio')
if __name__=='__main__':
 p=argparse.ArgumentParser()
 p.add_argument('action',choices=['check','search','monitor','inspect','ai','serve']);p.add_argument('folder',type=Path);p.add_argument('--out',type=Path);p.add_argument('--days',type=int,default=0)
 a=p.parse_args()
 if a.action=='serve':serve(a.folder)
 elif a.action=='check':print(Search(load(a.folder)).identity())
 else:
  if not a.out:p.error('請用 --out 指定新目錄')
  pull(a.folder,a.out,a.action,a.days);print('完成',a.out)

