"""Pandas reference for the 50-question challenge. No model or application plans."""
from pathlib import Path
import numpy as np,pandas as pd,json,gsw
base=Path('Data/processed/adjusted')
a,b='ARABIAN_SEA','BAY_OF_BENGAL'
refs={}
def record(n,k,value):
    refs.setdefault(n,[]).append([k,float(value)])
def value(n,d,v,k='mean'):
    x=d[v].dropna().astype(float)
    record(n,'count',len(x))
    if len(x):
        if k=='p90':r=x.quantile(.9)
        elif k=='iqr':r=x.quantile(.75)-x.quantile(.25)
        else:r=getattr(x,dict(minimum='min',maximum='max').get(k,k))()
        record(n,k,r)
def load(src,y=None):
    cols='temperature salinity temperature_qc salinity_qc temperature_spike salinity_spike time time_qc position_qc pressure_qc pressure depth_m region'.split()
    d=pd.read_parquet(base/(src+'_checked.parquet'),columns=cols if y else None,filters=[('year','=',y)] if y else None)
    d=d[(d.pressure_qc==1)&(d.position_qc==1)&(d.time_qc==1)].copy()
    for v in ['temperature','salinity','ph','bbp700','doxy','chlorophyll','nitrate']:
        if v not in d:continue
        good=d[v+'_qc']==1
        if v=='temperature':good &= d.temperature.between(np.select([d.depth_m<=50,d.depth_m<=200,d.depth_m<=500],[10,5,3],default=1),35)&(d.temperature_spike!=1)
        elif v=='salinity':good &= d.salinity.between(20,42)&(d.salinity_spike!=1)
        elif v!='ph':good &= d[v]>=0
        d.loc[~good,v]=np.nan
    return d
t,s='temperature','salinity'
def layer(d,z,axis='depth_m'):return d[d[axis].between(z-5,z+5)]
def month(d,m):return d[d.time.dt.month==m]
annual={};med={}
for y in range(2019,2026):
    d=load('prof',y)
    ar,bo=[d[d.region==sea] for sea in [a,b]]
    med[y]=layer(bo,45).salinity.median()
    annual[y]=layer(bo,85).temperature.astype(float).mean()
    if y==2021:
        for n,sea,m,z in [(1,bo,3,40),(2,bo,9,40),(3,bo,9,140),(4,ar,9,140),(5,ar,9,140)]:
            value(n,layer(month(sea,m),z),t,'median' if n==5 else 'mean')
        value(18,month(ar,8),s,'minimum')
        g=layer(ar,70)
        record(27,'correlation',g.temperature.corr(g.salinity))
        value(37,ar[ar.pressure==100],t)
    if y==2024:
        for n in [6,7,8,9,10]:
            for sea in ([bo] if n==10 else [ar,bo]):value(n,layer(sea,75 if n<8 else 275,'pressure' if n<9 else 'depth_m'),s)
        value(16,month(ar[ar.depth_m.between(20,60)],1),t)
        value(20,bo[bo.temperature.between(15.85,16.15)],'pressure','median')
        for v in (t,s):
            for sea in (ar,bo):value(22,layer(sea,55,'pressure'),v)
    if y==2023:
        record(17,'count',sum(bo.temperature<10))
        value(38,layer(bo,0),t)
    if y==2022:
        value(19,ar[ar.temperature.between(19.75,20.25)],'depth_m','median')
        for sea in (ar,bo):value(23,layer(sea,30),t,'p90')
    if y==2020:
        for _,x in layer(ar,90).groupby(lambda i:ar.time[i].month):value(21,x,t)
    del d,ar,bo
for n in [14,15]:
    for y in sorted(med,key=med.get,reverse=n==15)[:2]:
        record(n,'year',y);record(n,'median',med[y])
record(33,'slope',np.polyfit(list(annual),list(annual.values()),1)[0])
d=load('Sprof')
ar,bo=[d[d.region==sea] for sea in [a,b]]
for n in [11,12]:value(n,layer(ar[ar.year==2022],300),'doxy','mean' if n==11 else 'std')
record(13,'count',layer(ar[ar.year==2022],300).doxy.count())
value(24,bo[bo.year==2025],'nitrate','iqr')
value(25,layer(ar[ar.year==2023],100,'pressure'),'ph','median')
record(26,'months_observed',bo[(bo.year==2024)&bo.chlorophyll.notna()].time.dt.month.nunique())
x=layer(bo[bo.year==2025],180)
sa=gsw.SA_from_SP(x.salinity,x.pressure,x.longitude,x.latitude)
ct=gsw.CT_from_t(sa,x.temperature,x.pressure)
record(28,'mean',np.nanmean(100*x.doxy.astype(float)/gsw.O2sol(sa,ct,x.pressure,x.longitude,x.latitude)))
v=layer(ar,150,'pressure').groupby('year').doxy.mean()
record(34,'change',(v[2025]/v[2019]-1)*100)
for prop in ['ph','nitrate']:record(35,'count',bo[bo.year==2021][prop].count())
value(36,ar[ar.year==2024],'bbp700','median')
d=pd.read_parquet(base/'diagnostics.parquet')
for n,v,sea,y,k in [(30,'thermocline',a,2020,'median'),(31,'mld',b,2022,'mean'),(32,'heat100',a,2019,'mean')]:
    value(n,d[d.screened&(d.region==sea)&(d.year==y)],v,k)
g=pd.read_parquet(base/'ersst.parquet')
for _,d in g.groupby(['region','year']):
    record(29,'mean',np.mean([np.average(x.sst,weights=np.cos(np.radians(x.latitude.astype(float)))) for _,x in d.groupby('time')]))
Path('reports/audit50/refs.json').write_text(json.dumps(refs,allow_nan=False))
print(len(refs),'reference cases')
