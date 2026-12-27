"""Download a curated subset of the saved OpenAlex search results."""
from concurrent.futures import ThreadPoolExecutor
import json, re, requests, pymupdf
from pathlib import Path
from urllib.parse import urlsplit

root=Path('knowledge_base')
papers={}
for group, indices in zip(json.load(open('scripts/candidates.json')),[
    [0,1,2,4,6,7,8,12,13,14,17,18,20,25,28],
    [0,1,2,3,4,5,6,8,9,10,12,13,16,17,18,20,21,24,26],
    [0,1,2,3,4,5,7,8,9,10,11,12,13,14,15,16,17,19,23],
    [5,6,7,8,10,12,16,19,20,24]]):
    for i in indices:
        a=group[i]
        url=a['open_access']['oa_url'].replace('http://','https://')
        if urlsplit(url).hostname not in {'www.frontiersin.org','tos.org','os.copernicus.org','www.nature.com','journals.ametsoc.org','essd.copernicus.org','archimer.ifremer.fr','oceanrep.geomar.de','repository.library.noaa.gov','www.biogeosciences.net','link.springer.com','bg.copernicus.org'}:continue
        name=re.sub('[^a-zA-Z0-9]+','-',a['title'])[:62].strip('-')
        papers['research_papers/'+name+'.pdf']=dict(url=url,title=a['title'],year=a['publication_year'],doi=a['doi'],license=a['primary_location'].get('license'))
for name,url in [('Argo-user-manual-3.2','https://repository.oceanbestpractices.org/bitstream/handle/11329/346/Argo_user_manual_3.2.pdf'),('DMQC-Cookbook','https://repository.oceanbestpractices.org/bitstream/handle/11329/2355/82152.pdf')]:
    papers['qc_manuals/'+name+'.pdf']=dict(url=url,title=name)
def fetch(item):
    name,info=item
    path=root/name
    try:
        if not path.exists():
            r=requests.get(info['url'],timeout=22)
            if not r.ok or not r.content.startswith(b'%PDF'):return
            with pymupdf.open(stream=r.content,filetype='pdf') as doc:
                if len(doc)<2 or len(doc[0].get_text()+doc[1].get_text())<500:return
            path.write_bytes(r.content)
        return name
    except Exception:
        return
if __name__=='__main__':
    with ThreadPoolExecutor(5) as pool:
        names=list(filter(None,pool.map(fetch,papers.items())))
    print(len(names),names)
    (root/'papers.json').write_text(json.dumps({n:papers[n] for n in names},indent=2))
