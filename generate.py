import datetime as dt, email.utils, json, re, time, sys
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit
from xml.etree import ElementTree as ET
import requests
from bs4 import BeautifulSoup
try:
    import feedparser
except ImportError:
    feedparser=None
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'public'; FEEDS=OUT/'feeds'; STORE=ROOT/'state.json'
MEDIA='http://search.yahoo.com/mrss/'; ATOM='http://www.w3.org/2005/Atom'
ET.register_namespace('media',MEDIA); ET.register_namespace('atom',ATOM)
UTC=dt.timezone.utc
SESSION=requests.Session(); SESSION.headers['User-Agent']='CentralRSS/1.0 (RSS discovery; links to original articles)'

def now():return dt.datetime.now(UTC)
def clean(s):return ' '.join(BeautifulSoup(str(s or ''),'html.parser').get_text(' ',strip=True).split())
def date(s):
    if not s:return None
    try:
        d=dt.datetime.fromisoformat(str(s).replace('Z','+00:00'))
    except ValueError:
        try:d=email.utils.parsedate_to_datetime(s)
        except (ValueError,TypeError,OverflowError):return None
    return d.replace(tzinfo=UTC) if d.tzinfo is None else d.astimezone(UTC)
def normal(u):
    p=urlsplit(u);return urlunsplit((p.scheme,p.netloc,p.path or '/', '', ''))
def host(u):return (urlsplit(u).hostname or '').lower().removeprefix('www.')
def local(u,base):return urlsplit(u).scheme in ('http','https') and host(u)==host(base)
def get(u):
    with SESSION.get(u,timeout=(8,18),stream=True) as r:
        r.raise_for_status(); b=bytearray()
        for c in r.iter_content(65536):
            b.extend(c)
            if len(b)>5_000_000:raise ValueError('Respuesta demasiado grande')
        return bytes(b),r.url

def article(raw,url):
    soup=BeautifulSoup(raw,'html.parser')
    def meta(*names):
        for n in names:
            t=soup.find('meta',attrs={'property':n}) or soup.find('meta',attrs={'name':n})
            if t and t.get('content'):return t['content']
        return ''
    nodes=[]
    def walk(x):
        if isinstance(x,dict):
            ty=x.get('@type',[]);ty=[ty] if isinstance(ty,str) else ty
            if any(t in ('NewsArticle','Article','BlogPosting','ReportageNewsArticle','OpinionNewsArticle') for t in ty):nodes.append(x)
            for v in x.values():
                if isinstance(v,(dict,list)):walk(v)
        elif isinstance(x,list):
            for v in x:walk(v)
    for sc in soup.find_all('script',type='application/ld+json'):
        try:walk(json.loads(sc.string or sc.get_text()))
        except (ValueError,TypeError):pass
    n=nodes[0] if nodes else {}; h=soup.find('h1'); ar=soup.find('article'); tm=soup.find('time',attrs={'datetime':True})
    published=date(n.get('datePublished') or meta('article:published_time','datePublished','date') or (tm.get('datetime') if tm else ''))
    if not (n or meta('og:type')=='article' or (ar and h and published)):return None
    title=clean(n.get('headline') or meta('og:title','twitter:title') or (h.get_text() if h else ''))
    if not title:return None
    desc=clean(n.get('description') or meta('og:description','description','twitter:description'))[:500]
    image=n.get('image') or meta('og:image','twitter:image')
    if isinstance(image,list):image=image[0] if image else ''
    if isinstance(image,dict):image=image.get('url') or image.get('contentUrl') or ''
    canonical=soup.find('link',rel='canonical'); link=urljoin(url,canonical.get('href','')) if canonical else url
    if not local(link,url):link=url
    category=n.get('articleSection') or meta('article:section') or ''
    if isinstance(category,list):category=', '.join(map(str,category))
    return {'title':title,'link':normal(link),'description':desc,'image':urljoin(url,str(image)) if image else '', 'published':published.isoformat() if published else None,'category':clean(category)}

def native(raw,url,base):
    if feedparser is None:return []
    f=feedparser.parse(raw)
    result=[]
    for e in f.entries:
        link=urljoin(url,e.get('link','')); title=clean(e.get('title'))
        if not title or not local(link,base):continue
        p=date(e.get('published') or e.get('updated')); img=''
        for m in (e.get('media_content',[])+e.get('media_thumbnail',[])+e.get('enclosures',[])):
            if m.get('medium')=='image' or str(m.get('type','')).startswith('image/') or m in e.get('media_thumbnail',[]):img=m.get('url') or m.get('href') or '';break
        result.append({'title':title,'link':normal(link),'description':clean(e.get('summary'))[:500],'image':urljoin(url,img) if img else '', 'published':p.isoformat() if p else None,'category':clean((e.get('tags') or [{}])[0].get('term'))})
    return result

def discover(s):
    base=s['url']; raw,home=get(base); soup=BeautifulSoup(raw,'html.parser')
    candidates=[]
    for l in soup.find_all('link',href=True):
        if 'alternate' in l.get('rel',[]) and ('rss' in l.get('type','') or 'atom' in l.get('type','')):candidates.append(urljoin(home,l['href']))
    candidates += [urljoin(home,'/feed/'),urljoin(home,'/rss.xml'),urljoin(home,'/rss/')]
    for u in dict.fromkeys(candidates):
        if not local(u,base):continue
        try:
            b,final=get(u);arr=native(b,final,base)
            if arr:return arr,'RSS nativo'
        except (requests.RequestException,ValueError):pass
    links=[]
    for a in soup.select('article a[href], h2 a[href], h3 a[href], a[href]'):
        u=normal(urljoin(home,a['href'])); path=urlsplit(u).path
        if local(u,base) and path not in ('','/') and not re.search(r'/(?:category|categoria|tag|etiqueta|author|autor|page|wp-content|wp-json|feed|contacto|politica-de-privacidad|login|search)(?:/|$)|\.(?:jpg|png|pdf|xml|css|js|webp)$',path,re.I):
            if u not in links:links.append(u)
    arr=[]
    for u in links[:min(int(s.get('max_candidates',100)),120)]:
        try:
            b,final=get(u)
            if local(final,base):
                item=article(b,final)
                if item:arr.append(item)
        except (requests.RequestException,ValueError):pass
        time.sleep(.15)
    if not arr:raise RuntimeError('No se identificaron artículos con metadatos verificables; revisar estructura del sitio')
    return arr,'HTML y metadatos'

def write_feed(path,title,link,items):
    root=ET.Element('rss',version='2.0');ch=ET.SubElement(root,'channel')
    for k,v in [('title',title),('link',link),('description','Titulares y enlaces a las publicaciones originales.'),('language','es-ar'),('lastBuildDate',email.utils.format_datetime(now()))]:ET.SubElement(ch,k).text=v
    for a in items:
        it=ET.SubElement(ch,'item')
        for k,v in [('title',a['title']),('link',a['link']),('description',a['description']),('article_subtitle',a['description']),('source',a['source'])]:ET.SubElement(it,k).text=v
        ET.SubElement(it,'guid',isPermaLink='true').text=a['link']
        # La fecha de descubrimiento solo se usa cuando el medio no informa fecha.
        ET.SubElement(it,'pubDate').text=email.utils.format_datetime(date(a.get('published') or a['discovered']))
        if a.get('category'):ET.SubElement(it,'category').text=a['category']
        if a.get('image') and urlsplit(a['image']).scheme in ('http','https'):
            ET.SubElement(it,'article_image').text=a['image'];ET.SubElement(it,'{'+MEDIA+'}content',url=a['image'],medium='image');ET.SubElement(it,'{'+MEDIA+'}thumbnail',url=a['image'])
    ET.ElementTree(root).write(path,encoding='utf-8',xml_declaration=True)

def update(s,old):
    arr,method=discover(s);current=now(); entries={a['link']:a for a in old}; today=current.date(); used=sum(date(a['discovered']).date()==today for a in old); added=0
    for a in arr:
        if a['link'] in entries:continue
        if used+added>=int(s['daily_limit']):break
        a.update(source=s['name'],discovered=current.isoformat());entries[a['link']]=a;added+=1
    ordered=sorted(entries.values(),key=lambda a:date(a.get('published') or a['discovered']),reverse=True)
    return ordered[:150],method,added

def main():
    FEEDS.mkdir(parents=True,exist_ok=True); cfg=json.loads((ROOT/'sources.json').read_text()); state=json.loads(STORE.read_text()) if STORE.exists() else {}; statuses=[];all_items=[]
    for s in cfg['sources']:
        sid=s['id']; assert re.fullmatch(r'[a-z0-9-]+',sid)
        if not s['enabled']:statuses.append({'id':sid,'name':s['name'],'status':'desactivado'});continue
        old=state.get(sid,[])
        try:items,method,added=update(s,old);status={'status':'ok','method':method,'new':added}
        except Exception as e:items=old;status={'status':'error','error':str(e)[:300]};print(sid,status,file=sys.stderr)
        state[sid]=items;all_items+=items;write_feed(FEEDS/(sid+'.xml'),s['name'],s['url'],items);statuses.append(dict(status,id=sid,name=s['name'],url=s['url'],count=len(items),feed='feeds/'+sid+'.xml'))
    unique={a['link']:a for a in all_items};write_feed(FEEDS/'general.xml','Central RSS — todas las fuentes','https://eldiarioperonista.com.ar/',sorted(unique.values(),key=lambda a:date(a.get('published') or a['discovered']),reverse=True)[:300]);STORE.write_text(json.dumps(state,ensure_ascii=False,indent=2));(OUT/'status.json').write_text(json.dumps({'updatedAt':now().isoformat(),'sources':statuses},ensure_ascii=False,indent=2));print(json.dumps(statuses,ensure_ascii=False))
if __name__=='__main__':main()
