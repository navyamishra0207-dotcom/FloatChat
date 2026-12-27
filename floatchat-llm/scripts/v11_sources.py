"""Archive open articles cited by the supplemental review notes. Keep V10 index immutable."""
from pathlib import Path
import json,hashlib,re,datetime,requests
from bs4 import BeautifulSoup
root=Path('knowledge_base')
folder=root/'v11_originals'
folder.mkdir(exist_ok=True)
out=[]
catalog=json.loads(Path('reports/V10_DOCUMENT_MANIFEST.json').read_text(encoding='utf8'))
for url in sorted(set(a[1] for a in json.loads((root/'v11_glossary.json').read_text(encoding='utf8')))):
    match=re.match(r'https://(bg|os)\.copernicus\.org/articles/(\d+)/(\d+)/(\d+)/',url)
    if not match:continue
    slug='-'.join(match.groups())
    doi='10.5194/'+slug
    if any(doi in str(h.get('doi')) or match[0] in str(h.get('url')) for h in catalog):continue
    target=folder/(slug+'.html')
    if target.exists():raw=target.read_bytes()
    else:
        try:
            response=requests.get(url,timeout=20)
            response.raise_for_status()
            raw=response.content
        except requests.RequestException as exc:
            print(slug,type(exc).__name__,flush=True)
            continue
    doc=BeautifulSoup(raw,'html.parser')
    def meta(tag):return [x.get('content','') for x in doc.select('meta[name="citation_'+tag+'"]')]
    rights=next((a.get('href') for a in doc.select('a[href*="creativecommons.org/licenses/by/"]')),None)
    if not rights or doi not in str(meta('doi')) or len(doc.get_text(strip=True))<1300:
        print('manual verification needed',slug,meta('doi'),rights)
        continue
    if not target.exists():target.write_bytes(raw)
    out.append(dict(file=target.relative_to(root).as_posix(),title=meta('title')[0],authors=meta('author'),year=match[4],url=url,doi=doi,access=datetime.date.today().isoformat(),type='publisher page or article',license=rights,sha256=hashlib.sha256(raw).hexdigest(),purpose='Source retained for checking V11 notes',indexed_passages=0,issues=['Linked through attributed notes. Publisher snapshot may contain only the abstract.']))
    print(slug,len(raw),flush=True)
Path('reports/V11_sources.json').write_text(json.dumps(out,indent=2),encoding='utf8')

