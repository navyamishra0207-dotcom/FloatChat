"""Select open-access research from publisher hosts and verify publication IDs."""
import re,json,time,requests,hashlib,sys
from pathlib import Path
from urllib.parse import urlsplit
from concurrent.futures import ThreadPoolExecutor
from v6_sources import ROOT,fetch,digest
KB=ROOT/'knowledge_base'
stage=ROOT/'Data'/'library_v6'
stage.mkdir(exist_ok=True)
topics=['Arabian Sea oxygen minimum zone','Bay of Bengal salinity monsoon','Indian Ocean Dipole','Indian Ocean marine heatwaves','Arabian Sea upwelling productivity','Bay of Bengal tropical cyclones','Indian Ocean barrier layer','Argo ocean mixed layer','Argo floats salinity quality control','Biogeochemical Argo sensors calibration','Indian Ocean circulation','ocean oxygen solubility deoxygenation','Indian Ocean acidification','monsoon rainfall Indian Ocean','phytoplankton chlorophyll fluorescence ocean','Indian Ocean heat flux','Indian Ocean ENSO','ocean salinity stratification','Argo floats ocean heat content','Argo ocean sampling uncertainty']
def catalog():
    sources=json.loads((KB/'papers.json').read_text())
    seen={p.get('doi','') for p in sources.values()}
    seen.update(p['url'] for p in sources.values())
    results=[]
    for i,q in enumerate(topics):
        path=stage/f'search{i}.json'
        if not path.exists():
            resp=requests.get('https://api.openalex.org/works',params={'search':q,'filter':'is_oa:true,type:article,primary_location.license:cc-by','per_page':80,'select':'title,doi,publication_year,primary_location,is_retracted'},timeout=45)
            if not resp.ok:
                print('catalog error',resp.status_code,flush=True)
                if resp.status_code in (401,403,429):break
                continue
            path.write_text(json.dumps(resp.json()['results']))
            time.sleep(.8)
        count=0
        for p in json.loads(path.read_text()):
            loc=p['primary_location']
            u=loc.get('pdf_url') or ''
            doi=p['doi']
            if not doi or doi in seen or u in seen or p['is_retracted'] or loc['license']!='cc-by':continue
            if not re.search(r'Indian Ocean|Arabian Sea|Bengal|Argo\b|ocean acidification|oxygen minimum zone|global ocean|marine heatwave|ocean deoxygenation|chlorophyll fluorescence',p['title'],re.I):continue
            if re.search('COVID|plastic|Pacific Ocean|Atlantic Ocean|Arctic|Southern Ocean|Mediterranean|Baltic|paleo|Holocene|glacial|Pleistocene|Pliocene|corrigendum|retraction',p['title'],re.I):continue
            if not re.fullmatch(r'https://doi.org/10\.\d+/\S+',doi):continue
            if doi.startswith('https://doi.org/10.3389/'):
                u='https://www.frontiersin.org/articles/'+doi[16:]+'/pdf'
            host=urlsplit(u).hostname or ''
            if not (host.endswith('.copernicus.org') or host in ('www.frontiersin.org','www.nature.com','journals.plos.org','www.mdpi.com')):continue
            u=u.replace('http://','https://')
            seen.update((u,doi))
            results.append(dict(title=p['title'],url=u,doi=doi,license='cc-by',year=p['publication_year'],topic=q))
            count+=1
            if count==12:break
        print(i,count,flush=True)
    if not results:raise RuntimeError('No qualifying results')
    (stage/'catalog.json').write_text(json.dumps(results,indent=1))
def paper(p):
    dest=stage/(hashlib.sha256(p['doi'].encode()).hexdigest()[:16]+'.pdf')
    err=fetch((dest,p['url'],p['doi'],str(p['year']),p['topic'],p['license']))
    return dest,err
def download():
    import pymupdf as pdf
    catalog=json.loads((stage/'catalog.json').read_text())
    catalog=[p for p in catalog if not re.search(r'Black Sea|Atlantic|Atlantic|Baltic|genome|Lysogeny|Middle Miocene|Jurassic|Eocene|Pliocene|Pleistocene|Palaeo|millennia|Antarctic|Mediterranean|Arctic|North Pacific|South Pacific|Sea Turtles|tumor|mouse|disease|SARS|pathogen|virus|epidemic|R Package|fisheries management|microplastic|South China Sea|Gulf of Mexico|rainfall over (?:Africa|China)',p['title'],re.I)]
    out=KB/'papers.json'
    saved=json.loads(out.read_text())
    seen={x.get('doi') for x in saved.values()}
    failures=[]
    with ThreadPoolExecutor(3) as pool:
        for p,(path,error) in zip(catalog,pool.map(paper,catalog)):
            if p['doi'] in seen:continue
            if error:failures.append(error);continue
            try:
                with pdf.open(path) as d:
                    start=' '.join(page.get_text() for page in list(d)[:2]).lower()
                    if len(d)<3 or p['doi'][16:].lower() not in ''.join(start.split()):raise ValueError('doi')
                    if any(not page.get_text().strip() for page in d):raise ValueError('scanned')
                dest=KB/'research_papers'/(re.sub('[^a-zA-Z0-9]+','-',p['title'])[:60]+'-'+path.stem[:7]+'.pdf')
                dest.write_bytes(path.read_bytes())
                saved[dest.relative_to(KB).as_posix()]={**p,**json.loads(path.with_suffix('.pdf.json').read_text())}
                seen.add(p['doi'])
            except Exception as e:failures.append((p['doi'],str(e)[:100]))
    tmp=out.with_suffix('.tmp')
    tmp.write_text(json.dumps(saved,indent=2))
    tmp.replace(out)
    (stage/'failures.json').write_text(json.dumps(failures))
    print('total registered',len(saved),'failed',len(failures),failures[:2])
if __name__=='__main__':
    if 'catalog' in sys.argv:catalog()
    if 'download' in sys.argv:download()
