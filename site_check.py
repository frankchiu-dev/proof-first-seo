"""Bounded, same-origin public site checks. Scope requires authorization."""
import argparse,json,time,socket,ipaddress,sys
from urllib.parse import urljoin,urlsplit,urldefrag
from pathlib import Path
from html.parser import HTMLParser
from gsc import write,check
def clean(s):return ' '.join(s.split())
def uri(base,s):return urldefrag(urljoin(base,s.strip()))[0]
class Page(HTMLParser):
 def __init__(self,u,s):
  super().__init__();self.url=u;self.stack=[];self.links=[];self.title='';self.desc='';self.text='';self.anchor=None
  self.feed(s)
 def handle_starttag(self,t,attrs):
  a=dict(attrs)
  if t=='meta' and (a.get('name') or '').lower()=='description':self.desc=a.get('content') or ''
  if t=='a' and a.get('href'):
   pos=next((x for x in ['nav','aside','footer','header','article','main'] if x in self.stack),'unknown')
   try:self.anchor=[self.url,uri(self.url,a['href']),'','article' if pos=='main' else pos]
   except ValueError:self.anchor=None
  if t in ('a','header','footer','main','aside','nav','article','title','script','style','body','noscript'):self.stack.append(t)
 def handle_data(self,s):
  if any(x in self.stack for x in ('script','style','noscript')):return
  if 'title' in self.stack:self.title+=s
  if 'body' in self.stack:self.text+=s
  if self.anchor:self.anchor[2]+=s
 def handle_endtag(self,t):
  if t=='a' and self.anchor:
   self.anchor[2]=clean(self.anchor[2]);self.links.append(self.anchor);self.anchor=None
  if t in self.stack:del self.stack[len(self.stack)-1-self.stack[::-1].index(t):]
def main():
 import requests
 from defusedxml import ElementTree as ET
 p=argparse.ArgumentParser()
 p.add_argument('home');p.add_argument('out',type=Path);p.add_argument('--map');p.add_argument('--limit',type=int,default=30);p.add_argument('--render',action='store_true');p.add_argument('--browser',choices=['msedge','chrome','chromium'],default='chromium')
 a=p.parse_args();base=urlsplit(a.home)
 check(base.scheme=='https' and base.path in ('','/') and base.hostname and not base.query and not base.fragment and base.port in (None,443) and not base.username and not base.password,'請提供 HTTPS 網站根網址')
 home='https://'+base.netloc+'/';d=a.out;check(1<=a.limit<=500,'limit 1～500')
 def allowed(u):
  try:
   q=urlsplit(u);return q.scheme=='https' and q.netloc==base.netloc and not any(x in q.path.lower() for x in ['/wp-admin','/logout','/cart','/checkout','/wp-login']) and not q.query
  except ValueError:return False
 def guard(u):
  check(allowed(u),'排除範圍外、參數或敏感路徑')
  for r in socket.getaddrinfo(base.hostname,443):
   check(ipaddress.ip_address(r[4][0]).is_global,'只支援公開網站')
 guard(home)
 d.mkdir(parents=True,exist_ok=False);flag=d/'INCOMPLETE';flag.touch()
 warnings=[];http={};meta=[];links=[];pending=[home];listed=[];maps=[];samples={}
 def get(u):
  guard(u);time.sleep(.45)
  with requests.get(u,allow_redirects=False,timeout=12,stream=True,headers={'User-Agent':'SEOStudy/1.0'}) as r:
   data=bytearray()
   for part in r.iter_content(32768):
    data.extend(part);check(len(data)<=3000000,'超過 3 MB')
   return r.status_code,r.headers,bytes(data)
 import urllib.robotparser as rp
 robots=rp.RobotFileParser();code,_,body=get(home+'robots.txt')
 check(code in (200,404),'robots.txt 無法確認，停止')
 robots.parse(body.decode('utf-8','replace').splitlines() if code==200 else [])
 def fetch(u):
  check(robots.can_fetch('SEOStudy',u),'robots 排除')
  return get(u)
 if a.map:
  todo=[a.map]
  while todo and len(maps)<10:
   u=todo.pop(0)
   if u in maps:continue
   maps.append(u)
   try:
    s,h,b=fetch(u);check(s==200,'網站地圖 HTTP '+str(s))
    root=ET.fromstring(b);typ=root.tag.split('}')[-1];check(typ in ['sitemapindex','urlset'],'非網站地圖')
    for node in root:
     for el in node:
      if el.tag.split('}')[-1]!='loc' or not el.text:continue
      v=uri(u,el.text)
      if not allowed(v):warnings.append('略過地圖的跨站或參數網址');continue
      if typ=='sitemapindex':todo.append(v)
      else:listed.append(v)
   except Exception as e:warnings.append(u+' '+str(e))
  if todo:warnings.append('超過 10 份地圖，未讀完')
  listed=list(dict.fromkeys(listed));pending.extend(listed)
  check(listed,'地圖沒有可檢測網址 '+str(warnings[:2]))
 else:warnings.append('未提供網站地圖，無法排除未發現的孤島。請勿用於第 34 項。')
 seen=set();known=set(pending)
 for start in pending:
  if start in seen:continue
  if len(seen)>=a.limit:break
  seen.add(start);u=start;path=[];status='';first='';err=''
  try:
   for _ in range(6):
    check(u not in path,'轉址循環');path.append(u)
    status,h,b=fetch(u);first=first or status
    if status in [301,302,303,307,308]:
     check(h.get('Location'),'缺轉址目的');u=uri(u,h['Location']);status='';continue
    break
   else:raise ValueError('轉址超過上限')
   if status==200 and 'text/html' in h.get('Content-Type','').lower() and u not in samples:
    page=Page(u,b.decode('utf-8','replace'));samples[u]=page
    meta.append([u,clean(page.title),page.desc])
    for item in page.links:
     v=item[1]
     if not allowed(v):continue
     links.append(item)
     if v not in known:pending.append(v);known.add(v)
  except Exception as e:err=str(e);warnings.append(start+' '+err)
  http[start]=[start,first,u,err,status,' → '.join(path)]
 if known-seen:warnings.append(str(len(known-seen))+' 個網址未測')
 if a.render:
  from playwright.sync_api import sync_playwright
  rendered=[]
  with sync_playwright() as pw:
   browser=pw.chromium.launch(**({} if a.browser=='chromium' else {'channel':a.browser}))
   for u,pg in list(samples.items())[:10]:
    ctx=browser.new_context(service_workers='block');tab=ctx.new_page()
    def handle(route):
     req=route.request
     if req.method=='GET' and allowed(req.url) and robots.can_fetch('SEOStudy',req.url) and req.resource_type in ('document','script','stylesheet','xhr','fetch') and (req.resource_type!='document' or req.url==u):route.continue_()
     else:route.abort()
    ctx.route('**/*',handle)
    try:
     tab.goto(u,timeout=18000,wait_until='domcontentloaded');tab.wait_for_timeout(1500)
     js=Page(u,tab.content());ls=lambda x:json.dumps(sorted(set(i[1] for i in x.links if allowed(i[1]))),ensure_ascii=False)
     rendered.append([u,clean(pg.title),clean(js.title),clean(pg.text),clean(js.text),ls(pg),ls(js)])
    except Exception:warnings.append('渲染失敗 '+u)
    finally:ctx.close()
   browser.close()
  write(d,'render','page raw_title js_title raw_text js_text raw_links js_links',rendered)
  warnings.append('渲染最多 10 頁，僅允許同站無參數資源，等待 1.5 秒；外部腳本可能未載入。')
 write(d,'urls','page',[[v] for v in (listed or sorted(known))])
 write(d,'http','page status final_url error final_status path',http.values())
 write(d,'links','source target anchor area',links)
 write(d,'meta','page title description',meta)
 cfg=dict(home=home,property=home,title_limit=30,description_limit=80,coverage='只取同主機 HTTPS 無參數 HTML；連入分析不展開轉址，main 視為正文。',sitemap=bool(a.map),checked=len(seen),parsed=len(meta),warnings=warnings)
 (d/'config.json').write_text(json.dumps(cfg,ensure_ascii=False,indent=2),encoding='utf8')
 flag.unlink();print('已檢查',len(seen),'頁；解析',len(meta),'頁。警告',len(warnings),warnings[:3])
if __name__=='__main__':main()

