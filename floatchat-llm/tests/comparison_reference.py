"""Separate pandas/NumPy aggregation over the prepared local data for regional_matrix."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from collections import defaultdict
root=Path('Data/processed/adjusted')
cases=defaultdict(list)
for line in Path('reports/logs/comparison_final.jsonl').read_text(encoding='utf8').splitlines():
    r=json.loads(line)
    cases[r['v']].append(r)

def observations(v):
    if v=='sst':
        x=pd.read_parquet(root/'ersst.parquet').dropna(subset=['sst'])
        x['w']=np.cos(np.radians(x.latitude.astype(float)))
        x['wx']=x.sst*x.w
        y=x.groupby(['region','year','time'])[['wx','w']].sum().reset_index()
        return y.assign(sst=y.wx/y.w)
    if v in ('rain','wind','wind_u','wind_v','latent','sensible','oisst'):
        x=pd.read_parquet(root/'environment.parquet')
        return x[x.field==v].rename(columns={'value':v})
    if v in ('thermocline','halocline','pycnocline','heat100','mld'):
        x=pd.read_parquet(root/'diagnostics.parquet')
        return x[x.screened & (x.position_qc==1) & (x.time_qc==1) & (x.pressure_qc==1)]
    derived=v in ('sigma0','ct','oxygen_sat','aou')
    cols={'region','year','pressure','depth_m','time_qc','position_qc','pressure_qc',v}
    needed={'temperature','salinity'} if derived else {v}-{'depth_m','pressure'}
    if v in ('oxygen_sat','aou'):needed.add('doxy')
    for k in needed:
        cols.update([k,k+'_qc'])
        if k in ('temperature','salinity'):cols.add(k+'_spike')
    tab='Sprof' if needed & {'chlorophyll','doxy','ph','nitrate','bbp700'} else 'prof'
    x=pd.read_parquet(root/(tab+('_derived' if derived else '_checked')+'.parquet'),columns=sorted(cols))
    keep=x.filter(regex='_qc$').eq(1).all(axis=1)
    if 'temperature' in needed:
        lower=np.select([x.depth_m<=50,x.depth_m<=200,x.depth_m<=500],[10,5,3],1)
        keep &= x.temperature.between(lower,35) & x.temperature_spike.ne(1)
    if 'salinity' in needed:keep &= x.salinity.between(20,42) & x.salinity_spike.ne(1)
    for k in needed & {'doxy','chlorophyll','bbp700'}:keep &= x[k].ge(0)
    return x.loc[keep,list({'region','year','depth_m','pressure',v})]

checks=0
empty=0
for v,turns in cases.items():
    x=observations(v).dropna(subset=[v])
    for i,turn in enumerate(turns):
        if i in (1,4):continue
        y=x if i==0 and x.year.min()>=2019 and x.year.max()<=2025 else x[x.year.between(2019,2025)] if i==0 else x[x.year==2022]
        if i==5:y=y[y.depth_m.between(95,105)]
        if i==6:y=y[y.pressure.between(245,255)]
        metric='mean' if i in (0,2) else 'median'
        rows={r['region']:r for r in turn['rows'] if r['count']}
        assert set(rows)==set(y.region),(v,i,rows.keys(),set(y.region))
        if not rows:empty+=1
        for region,z in y.groupby('region'):
            a=z[v].to_numpy(dtype=float)
            b=rows[region]
            assert len(a)==b['count'] and np.isclose(getattr(np,metric)(a),b[metric],rtol=1e-6,atol=1e-10),(v,i,region,len(a),b['count'],getattr(np,metric)(a),b[metric])
            checks+=1
    del x,y,z,a
    print(v,checks,empty,flush=True)
assert len(cases)==26
print('Verified regional count/value pairs',checks,'empty queries',empty)

