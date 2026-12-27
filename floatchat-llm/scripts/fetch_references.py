"""Fetch public references for local search. Run manually to refresh."""
import json
from pathlib import Path
import requests
from bs4 import BeautifulSoup
from build_knowledge_base import KB

def fetch():
    sources = {}
    for route in ['about','how-do-floats-work','data/how-to-use-argo-files','data/data-faq','faq']:
        sources['argo_documentation/'+route.split('/')[-1]+'.txt']='https://argo.ucsd.edu/'+route+'/'
    for journal, volume, page, year in [('bg',9,5095,2012),('bg',15,159,2018),('os',17,1677,2021)]:
        name=f'{journal}-{volume}-{page}-{year}.pdf'
        sources['research_papers/'+name]=f'https://{journal}.copernicus.org/articles/{volume}/{page}/{year}/{name}'
    for name,url in sources.items():
        try:
            response=requests.get(url,timeout=35)
            response.raise_for_status()
            data=response.content
            if name.endswith('.txt'):
                soup=BeautifulSoup(data,'html.parser')
                body=soup.select_one('.entry-content') or soup.select_one('article') or soup.select_one('main')
                data=body.get_text(' ',strip=True).encode()
                if len(data)<500: raise ValueError('Short page')
            elif not data.startswith(b'%PDF'): raise ValueError('Invalid PDF')
            path=KB/name
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(data)
            print(name,len(data))
        except Exception as error:
            print(name,error)
    (KB/'sources.json').write_text(json.dumps(sources,indent=2))

if __name__=='__main__':
    fetch()
