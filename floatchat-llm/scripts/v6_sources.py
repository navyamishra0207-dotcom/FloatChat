"""Fetch regional subsets, keeping the original snapshot untouched."""
from pathlib import Path
import requests, re, hashlib, time, json, sys, concurrent.futures as cf
from datetime import datetime,timezone
from urllib.parse import urlparse

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'Data'
HIST=DATA/'historical'
ENV=DATA/'environment'
ARGO='https://data-argo.ifremer.fr/'
PSL='https://psl.noaa.gov/thredds/'
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def fetch(item):
    path,url,citation,version,purpose,terms=item
    path.parent.mkdir(exist_ok=True,parents=True)
    meta=path.with_suffix(path.suffix+'.json')
    if meta.exists() and path.exists():
        old=json.loads(meta.read_text())
        if old['url']==url and old['sha256']==digest(path):return
    tmp=path.with_suffix(path.suffix+'.part')
    for retry in range(3):
        try:
            with requests.get(url,stream=True,timeout=(15,100)) as r:
                r.raise_for_status()
                if urlparse(r.url).scheme!='https':raise ValueError('insecure redirect')
                with tmp.open('wb') as f:
                    for chunk in r.iter_content(128*1024):
                        f.write(chunk)
                        if f.tell()>90_000_000:raise ValueError('over 90 MB limit')
                with tmp.open('rb') as f:header=f.read(8)
                if not header.startswith((b'CDF',b'\x89HDF') if path.suffix=='.nc' else (b'%PDF',)):raise ValueError('bad signature')
                if not r.headers.get('Content-Encoding') and int(r.headers.get('Content-Length',tmp.stat().st_size))!=tmp.stat().st_size:raise ValueError('short response')
                rec=dict(url=url,final_url=r.url,accessed=datetime.now(timezone.utc).isoformat(),modified=r.headers.get('Last-Modified'),sha256=digest(tmp),bytes=tmp.stat().st_size,citation=citation,version=version,purpose=purpose,terms=terms)
                tmp.replace(path)
                meta.write_text(json.dumps(rec,indent=2))
                return
        except (requests.RequestException,ValueError) as exc:
            reason=str(exc)[:250]
            if '404' in reason or '403' in reason:break
            time.sleep(2**retry)
    return (path.name,reason)
def history():
    for kind in ('Sprof','prof'):
        for file,rel in json.loads((HIST/(kind+'.json')).read_text()).items():
            if not re.fullmatch(r'\d+_'+kind+r'\.nc',file) or not re.fullmatch(r'dac/\w+/\d+/'+re.escape(file),rel):raise ValueError(file)
            if not (DATA/'argo_qc'/file).exists():
                yield HIST/file,ARGO+rel,'https://doi.org/10.17882/42182','GDAC multi-profile, version by modification and SHA256','2005–2018 regional Argo','https://argo.ucsd.edu/data/acknowledging-argo/'
def environment():
    nc='ncep.reanalysis.derived/surface_gauss/'
    for name,var,source,first,last,ver in [
        ('wind_u','uwnd',nc+'uwnd.10m.mon.mean.nc',2005,2025,'ncep.reanalysis'),
        ('wind_v','vwnd',nc+'vwnd.10m.mon.mean.nc',2005,2025,'ncep.reanalysis'),
        ('latent','lhtfl',nc+'lhtfl.mon.mean.nc',2005,2025,'ncep.reanalysis'),
        ('sensible','shtfl',nc+'shtfl.mon.mean.nc',2005,2025,'ncep.reanalysis'),
        ('ersst_early','sst','noaa.ersst.v5/sst.mnmean.nc',2005,2018,'noaa.ersst.v5'),
        ('rain','precip','gpcp/precip.mon.mean.nc',2005,2025,'gpcp'),
        *(('sst'+str(y),'sst',f'noaa.oisst.v2.highres/sst.day.mean.{y}.nc',y,y,'noaa.oisst.v2.highres') for y in range(2005,2026))]:
        url=PSL+'ncss/grid/Datasets/'+source+f'?var={var}&north=25&west=50&east=96&south=5&time_start={first}-01-01T00:00:00Z&time_end={last}-12-31T00:00:00Z&accept=netcdf4'
        yield ENV/(name+'.nc'),url,'https://psl.noaa.gov/data/gridded/data.'+ver+'.html',ver,'NOAA PSL regional '+name,'https://www.noaa.gov/disclaimer'
if __name__=='__main__':
    mode=sys.argv[1]
    items=list({'history':history,'environment':environment}[mode]())
    errors=[]
    with cf.ThreadPoolExecutor(4 if mode=='history' else 2) as pool:
        for i,r in enumerate(pool.map(fetch,items),1):
            if r:errors.append(r)
            if i%20==0 or i==len(items):print(mode,i,len(items),'errors',len(errors),flush=True)
    (DATA/(mode+'_errors.json')).write_text(json.dumps(errors,indent=2))
    print(errors[:4])
    if errors:sys.exit(1)
