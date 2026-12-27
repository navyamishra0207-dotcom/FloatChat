"""Build a separate, resumable GDAC regional core product. Never overwrite the V8 product."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import hashlib,json,re
from datetime import datetime,timezone
from fetch_qc import get,root
from build_adjusted import extract
from prepare_adjusted import annotate
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import duckdb

folder=root/'v9_core'
def download(pair):
    name,rel=pair
    f=folder/name
    meta=folder/(name+'.json')
    if not f.exists() or not meta.exists():
        try:r=get(rel)
        except RuntimeError:return None
        f.write_bytes(r.content)
        meta.write_text(json.dumps(dict(url=r.url,retrieved=datetime.now(timezone.utc).isoformat(),modified=r.headers.get('Last-Modified'),sha256=hashlib.sha256(r.content).hexdigest())))
    if hashlib.sha256(f.read_bytes()).hexdigest()!=json.loads(meta.read_text())['sha256']:raise ValueError(name)
    return f
def main():
    folder.mkdir(exist_ok=True)
    key='ar_index_global_prof.txt.gz'
    ix=download((key,key))
    if not ix:raise RuntimeError('Could not reach GDAC')
    files={}
    for x in pd.read_csv(ix,comment='#',chunksize=150000,dtype={'date':str},encoding_errors='replace'):
        ok=x.date.str.startswith('2026',na=False)&x.latitude.ge(5)&x.longitude.between(50,96)&(x.latitude.le(23)|(x.longitude.lt(78)&x.latitude.le(25)))
        for name in x.loc[ok,'file']:
            dac,wmo=name.split('/')[:2]
            if wmo.isdigit() and re.fullmatch('[a-zA-Z0-9_]+',dac):files[wmo+'_prof.nc']=f'dac/{dac}/{wmo}/{wmo}_prof.nc'
    print('platforms',len(files),flush=True)
    with ThreadPoolExecutor(3) as pool:
        paths=list(pool.map(download,files.items()))
    if not files or not all(paths):
        print('missing',[k for k,p in zip(files,paths) if not p])
        raise SystemExit('Partial download. Resume before activation.')
    out=folder/'core2026.parquet'
    temp=out.with_suffix('.building')
    writer=None
    try:
        for f in paths:
            df=extract(f,2026,2026)
            if df is None:continue
            table=annotate(pa.Table.from_pandas(df,preserve_index=False))
            if not writer:writer=pq.ParquetWriter(temp,table.schema,compression='zstd')
            writer.write_table(table.cast(writer.schema))
    finally:
        if writer:writer.close()
    if not writer:raise RuntimeError('No adjusted levels')
    with duckdb.connect() as db:
        db.execute("set TimeZone='UTC'")
        db.read_parquet(str(temp)).create_view('levels')
        n,unique,first,last=db.execute('select count(*),count(distinct (platform,profile_index,level_index)),min(time),max(time) from levels').fetchone()
        assert n==unique and first.year==last.year==2026
        counts=db.execute("""select region,count(distinct platform),count(*) filter(temperature_qc=1),count(*) filter(salinity_qc=1) from levels where time_qc=1 and position_qc=1 and pressure_qc=1 group by region""").fetchall()
        assert len(counts)==2
    manifest=dict(doi='https://doi.org/10.17882/42182',purpose='Regional 2026 adjusted core temperature and practical salinity',levels=n,start=str(first),end=str(last),coverage=counts,sha256=hashlib.sha256(temp.read_bytes()).hexdigest(),files={name:json.loads((folder/(name+'.json')).read_text()) for name in [key,*files]})
    temp.replace(out)
    (folder/'manifest.json').write_text(json.dumps(manifest,indent=2))
    print(n,counts,last)
if __name__=='__main__':main()
