"""Independent pandas reference, intentionally does not import the app's query engine."""
import pandas as pd
import numpy as np
from pathlib import Path
import json
root=Path('Data/processed/adjusted')
out={}
def put(n,*vals):
    out[n]=vals
    print(n,*vals,flush=True)
def load(table,fields,filters=None):
    cols='region time platform year pressure depth_m cycle latitude longitude pressure_qc time_qc position_qc'.split()
    for v in fields:
        cols.extend([v,v+'_qc'])
        if v in ('salinity','temperature'):cols.append(v+'_spike')
    d=pd.read_parquet(root/(table+'_checked.parquet'),columns=cols,filters=filters)
    d=d[d.pressure_qc.eq(1)&d.position_qc.eq(1)&d.time_qc.eq(1)].copy()
    for v in fields:
        good=d[v+'_qc'].eq(1)
        if v=='temperature':
            lo=np.select([d.depth_m<=50,d.depth_m<=200,d.depth_m<=500],[10,5,3],default=1)
            good &= d.temperature.between(lo,35)&d.temperature_spike.ne(1)
        elif v=='salinity':good &= d.salinity.between(20,42)&d.salinity_spike.ne(1)
        elif v!='ph':good &= d[v]>=0
        d.loc[~good,v]=np.nan
    return d
a,b='ARABIAN_SEA','BAY_OF_BENGAL'
d=load('Sprof',['ph','chlorophyll','bbp700','doxy','nitrate'])
for n,sea in [(1,a),(1,b),(20,b)]:
    x=d[(d.region==sea)&d.ph.notna()]
    print(n,sea,len(x),x.platform.nunique(),x.time.dt.strftime('%Y-%m').nunique(),x.year.unique())
    out.setdefault(n,[]).append([len(x),x.platform.nunique(),x.time.dt.strftime('%Y-%m').nunique()])
def stat(x):
    x=x.dropna().astype(float)
    return len(x),x.mean(),x.median(),x.quantile(.75)
for n,y in [(2,2025),(3,2022)]:
    put(n,*stat(d.loc[(d.region==b)&(d.year==y)&d.depth_m.between(50,150),'ph']))
put(4,*[stat(d.loc[(d.region==a)&(d.year==2024)&d.pressure.between(p-5,p+5),'nitrate']) for p in [50,500]])
for n,mask,v,w in [(5,(d.region==b)&(d.year==2025)&(d.depth_m>200),'nitrate','doxy'),(6,(d.region==b)&(d.year==2025)&(d.depth_m<=100),'nitrate','doxy'),(10,(d.region==a)&(d.year==2021)&(d.depth_m<=75),'chlorophyll','bbp700')]:
    x=d.loc[mask,[v,w]].dropna()
    put(n,len(x),x[v].corr(x[w]))
x=d[(d.region==a)&(d.depth_m<=40)]
g=x.groupby(x.time.dt.month).chlorophyll
put(7,g.mean().nlargest(3).to_dict())
put(8,g.median().nsmallest(2).to_dict())
put(9,*[stat(d.loc[(d.region==s)&(d.year==2023)&d.depth_m.between(10,100),'bbp700']) for s in [a,b]])
x=d[(d.region==b)&d.pressure.between(300,600)&(d.year==2021)]
put(11,x.loc[x.doxy.idxmax(),['doxy','platform','cycle','time','depth_m','latitude','longitude']].to_dict())
d=load('prof',['temperature','salinity'],[('year','=',2022)])
put(12,len(d[(d.region==a)&(d.time.dt.month==4)&(d.temperature>25)&(d.salinity>36)]))
put(16,*[stat(d.loc[(d.region==s)&(d.time.dt.month==8)&(d.depth_m<=10),'salinity']) for s in [a,b]])
d=load('prof',['temperature'],[('year','=',2020),('region','=',b)])
put(13,*stat(d.loc[d.temperature.between(17.8,18.2),'depth_m']))
d=load('prof',['temperature'],[('year','=',2023),('pressure','<',170)])
for n,mask in [(14,(d.region==a)&d.pressure.between(145,155)),(15,(d.region==b)&d.depth_m.between(145,155))]:
    x=d[mask]
    g=x.groupby((x.time.dt.month%12)//3).temperature
    put(n,(g.mean() if n==14 else g.std()).to_dict())
Path('reports/audit20/reference.json').write_text(json.dumps(out,default=str,indent=2).replace('NaN','null'))
