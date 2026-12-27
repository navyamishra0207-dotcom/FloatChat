"""Add publicly accessible reference material to the local retrieval library."""
import json,requests
from bs4 import BeautifulSoup
from pathlib import Path
root=Path('knowledge_base')
registry=root/'sources.json'
urls=json.loads(registry.read_text())
folder=root/'guidance'
folder.mkdir(exist_ok=True)
for name,url in {
'USGS-dissolved-oxygen':'https://www.usgs.gov/water-science-school/science/dissolved-oxygen-and-water',
'NOAA-photosynthetic-plankton':'https://oceanservice.noaa.gov/facts/ocean-oxygen.html',
'NASA-cyclone-mixing':'https://science.nasa.gov/earth/earth-observatory/cyclone-effects-run-deep-144221/',
'BGC-Argo-guide':'https://www.frontiersin.org/journals/marine-science/articles/10.3389/fmars.2019.00502/full',
'TEOS-oxygen':'https://www.teos-10.org/pubs/gsw/v3_04/html/gsw_O2sol.html'}.items():
    if (folder/(name+'.txt')).exists():continue
    try:
        r=requests.get(url,timeout=25);r.raise_for_status()
        soup=BeautifulSoup(r.content,'html.parser')
        article=soup.find('main') or soup
        for node in article.select('nav,footer,script,style,header,aside'):node.decompose()
        body='\n'.join(x.get_text(' ',strip=True) for x in article.select('p,pre,h2,h3'))
        if len(body)<400:raise ValueError('No article')
        dest=folder/(name+'.txt')
        dest.write_text(body,encoding='utf8')
        urls[dest.relative_to(root).as_posix()]=url
        print(name,len(body),flush=True)
    except Exception as e:print(name,type(e).__name__,flush=True)
registry.write_text(json.dumps(urls,indent=2),encoding='utf8')
