"""Download only the Argo float files needed by the two local raw-variable datasets."""
from pathlib import Path
import requests,concurrent.futures as cf,gzip,json,re
import pandas as pd
from datetime import datetime,timezone
root=Path(__file__).resolve().parents[1]/'Data'
cache=root/'argo_qc'
cache.mkdir(exist_ok=True)
hosts=['https://data-argo.ifremer.fr/','https://argo-gdac-sandbox.s3.eu-west-3.amazonaws.com/pub/']
def get(rel):
    for host in hosts:
        try:
            r=requests.get(host+rel,timeout=75)
            if r.ok and r.content.startswith((b'CDF',b'\x89HDF',b'\x1f\x8b')):
                return r
        except requests.RequestException:
            continue
    raise RuntimeError(rel)
def save(rel):
    dest=cache/rel.split('/')[-1]
    if dest.exists():return
    try:
        r=get(rel)
        dest.with_suffix('.part').write_bytes(r.content)
        dest.with_suffix('.part').replace(dest)
        dest.with_suffix('.json').write_text(json.dumps(dict(url=r.url,retrieved=datetime.now(timezone.utc).isoformat(),modified=r.headers.get('Last-Modified'))))
    except Exception as e:print('failed',e,flush=True)
if __name__=='__main__':
    index=cache/'ar_index_global_meta.txt.gz'
    if not index.exists():index.write_bytes(get(index.name).content)
    dacs={}
    for line in gzip.open(index,'rt',encoding='utf8',errors='replace'):
        m=re.match(r'([a-z0-9_]+)/([0-9]+)/',line)
        if m:dacs[int(m[2])]=m[1]
    print(len(dacs),flush=True)
    files=[]
    for source,kind in [('incois','prof'),('doxy','Sprof')]:
        ids=pd.read_parquet(root/'processed'/f'{source}_clean.parquet',columns=['platform']).platform.unique()
        print(source,'missing index',set(ids)-dacs.keys(),flush=True)
        files.extend(f'dac/{dacs[i]}/{i}/{i}_{kind}.nc' for i in ids if i in dacs)
    with cf.ThreadPoolExecutor(5) as pool:
        for i,_ in enumerate(pool.map(save,files)):
            if i%20==0:print(i,len(files),flush=True)
