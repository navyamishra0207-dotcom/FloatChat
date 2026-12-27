"""Immutable 2026 BGC extract, checked separately from the 2019–25 benchmark."""
import csv,hashlib,json,re
from datetime import datetime,timezone
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
from v8_inventory import folder
from fetch_qc import get
from build_adjusted import extract
from pathlib import Path

def candidates():
    files={}
    with (folder/'candidate_profiles.csv').open() as src:
        for r in csv.DictReader(src):
            if not r['date'].startswith('2026'):continue
            modes=dict(zip(r['parameters'].split(),r['parameter_data_mode']))
            if modes.get('PRES') not in ('A','D') or not any(modes.get(k) in ('A','D') for k in ['DOXY','NITRATE','PH_IN_SITU_TOTAL','CHLA','BBP700']):continue
            dac,wmo=r['file'].split('/')[:2]
            if not re.fullmatch('[a-zA-Z0-9_]+',dac) or not wmo.isdigit():raise ValueError('Index format')
            files[wmo+'_Sprof.nc']=f'dac/{dac}/{wmo}/{wmo}_Sprof.nc'
    return files

def fetch(item):
    name,rel=item
    f=folder/name
    side=f.with_suffix('.json')
    if not f.exists() or not side.exists():
        try:r=get(rel)
        except RuntimeError:
            print('missing',name,flush=True)
            return
        f.write_bytes(r.content)
        side.write_text(json.dumps(dict(url=r.url,accessed=datetime.now(timezone.utc).isoformat(),modified=r.headers.get('Last-Modified'),sha256=hashlib.sha256(r.content).hexdigest())))
    if json.loads(side.read_text())['sha256']!=hashlib.sha256(f.read_bytes()).hexdigest():raise ValueError(name)
    print('verified',name,flush=True)
    return f

def main():
    files=candidates()
    if not files:raise ValueError('No matching index entries')
    with ThreadPoolExecutor(3) as pool:
        paths=list(pool.map(fetch,files.items()))
    if not all(paths):raise SystemExit('Incomplete inventory. Rerun to resume.')
    frames=[extract(f,2026,2026) for f in paths]
    df=pd.concat([x for x in frames if x is not None],ignore_index=True)
    assert not df.duplicated(['platform','profile_index','level_index']).any()
    assert df.year.eq(2026).all()
    good=df[df.position_qc.eq(1)&df.time_qc.eq(1)&df.pressure_qc.eq(1)]
    coverage={}
    for k in ['doxy','ph','chlorophyll','nitrate','bbp700']:
        x=good[good[k+'_qc'].eq(1)&good[k].notna()]
        if k!='ph':x=x[x[k]>=0]
        coverage[k]={r:dict(floats=int(g.platform.nunique()),levels=len(g),months=sorted(g.time.dt.month.unique().tolist())) for r,g in x.groupby('region')}
    path=folder/'bgc2026.parquet'
    df.to_parquet(path,index=False)
    manifest=dict(coverage=coverage,files={p.name:json.loads(p.with_suffix('.json').read_text()) for p in paths},doi='https://doi.org/10.17882/42182',sha256=hashlib.sha256(path.read_bytes()).hexdigest(),purpose='Separate 2026 BGC measurement queries',index=json.loads((folder/'source.json').read_text()))
    (folder/'manifest.json').write_text(json.dumps(manifest,indent=2))
    print(len(df),coverage)
if __name__=='__main__':main()
