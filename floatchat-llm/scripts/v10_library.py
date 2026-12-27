"""Incremental, independent supplemental index. Preserve the existing source files."""
from pathlib import Path
import requests,bs4,hashlib,json,re,datetime,time
from urllib.parse import urljoin,urlparse
from semantic import embed
import numpy as np
base=Path('knowledge_base/v10')
base.mkdir(exist_ok=True)
def get(url):
    name=base/(hashlib.sha256(url.encode()).hexdigest()[:20]+'.html')
    if not name.exists():
        try:
            r=requests.get(url,timeout=20)
            r.raise_for_status()
            if urlparse(r.url).hostname!=urlparse(url).hostname or 'html' not in r.headers.get('content-type','').lower():return None,None
            name.write_bytes(r.content)
        except requests.RequestException as e:
            print(type(e).__name__,url,flush=True)
            return None,None
    soup=bs4.BeautifulSoup(name.read_bytes(),'html.parser')
    return soup,name
def main():
    book='https://rwu.pressbooks.pub/webboceanography/'
    urls=['https://www.teos-10.org/pubs/gsw/html/gsw_'+x+'.html' for x in ['SP_from_C','SA_from_SP','CT_from_t','sigma0','z_from_p','O2sol','Nsquared','alpha','beta']]
    urls+=['https://www.go-bgc.org/data/data-faq','https://argo.ucsd.edu/data/how-to-use-argo-files/','https://oceanexplorer.noaa.gov/ocean-fact/upwelling/']
    urls+=['https://os.copernicus.org/articles/17/1677/2021/os-17-1677-2021.html','https://bg.copernicus.org/articles/18/5967/2021/bg-18-5967-2021.html']
    docs=[]
    for u in dict.fromkeys(urls):
        soup,f=get(u)
        if not soup:continue
        node=soup.select_one('.article-section, .entry-content, .chapter-content, article, main, #content') or soup.body
        if 'copernicus' in u:node=soup.body
        if not node or not soup.title:continue
        for tag in node.select('figure,aside,footer,nav,script,style,form,.references,.glossary-tooltip,.wp-caption'):tag.decompose()
        title=' '.join(soup.title.stripped_strings)
        if re.search('not found|access denied|captcha',title,re.I):continue
        parts=[]
        for p in node.select('p,h2,h3,pre,tr'):
            if p.find_parent(['li','tr']) or p.select_one('p'):continue
            s=' '.join(p.get_text(' ',strip=True).split())
            if 'copernicus' in u and (p.name!='p' or p.find_parent(class_=re.compile('references|bibtex|ref-list')) or s.count('doi.org') or s.count('et al.')>10):continue
            if len(s)<60 or re.search(r'javascript|Share this|click here|last updated|creative commons|citation:|https?://|copyright|find out more',s,re.I):continue
            parts.append(s)
        if not parts:continue
        meta=dict(title=title[:160],url=u,source=f.relative_to('knowledge_base').as_posix(),sha256=hashlib.sha256(f.read_bytes()).hexdigest(),accessed=datetime.datetime.fromtimestamp(f.stat().st_mtime,datetime.timezone.utc).isoformat(),author=', '.join(t.get('content','') for t in soup.select('meta[name=citation_author]')[:2]) or urlparse(u).hostname,doi=next((t.get('content') for t in soup.select('meta[name=citation_doi]')),None),license=next((a['href'] for a in soup.select('a[href*="creativecommons.org/licenses/"]')),'Public access. Verify rights before redistribution.'))
        print(title[:40],len(parts),flush=True)
        parts=list(dict.fromkeys(parts))
        for i,p in enumerate(parts):
            for j in range(0,len(p),1000):
                chunk=p[max(0,j-120):j+1000]
                docs.append(dict(**meta,ordinal=i,text=chunk,page=None,parent_context=' '.join(parts[max(0,i-1):i+2])[:2200]))
    if not docs:raise SystemExit('No usable text')
    text=json.dumps(docs,ensure_ascii=False)
    if (base/'passages.json').exists() and (base/'passages.json').read_text(encoding='utf8')==text and (base/'vectors.npy').exists():return
    vec=np.vstack([embed([x['title']+' '+x['text'] for x in docs[i:i+16]]) for i in range(0,len(docs),16)])
    np.save(base/'vectors.npy',vec)
    (base/'passages.json').write_text(text,encoding='utf8')
    print(len(set(x['url'] for x in docs)),len(docs))
if __name__=='__main__':main()
