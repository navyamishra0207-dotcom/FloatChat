"""Score the reserved questions only after recording the first run."""
from pathlib import Path
import pandas as pd,numpy as np,json
exec(Path('tests/reference200.py').read_text().split('for source in (')[0])
a,b='ARABIAN_SEA','BAY_OF_BENGAL'
s=qc(read('Sprof_checked'))
out={}
def val(n,field,value,op=0,k=0):out.setdefault(n,[]).append([op,k,field,value])
by=[]
for year in range(2019,2026):
    cols='region pressure time depth_m temperature salinity temperature_qc salinity_qc position_qc pressure_qc time_qc temperature_spike salinity_spike'.split()
    d=qc(pd.read_parquet(base/'prof_checked.parquet',columns=cols,filters=[('year','=',year)]))
    by.append((year,d.loc[(d.region==a)&d.pressure.between(75,85),'temperature'].mean(),d.loc[(d.region==b)&d.depth_m.between(245,255),'temperature'].mean()))
    if year==2021:
        x=d.loc[(d.region==b)&d.temperature.between(16.8,17.2),'depth_m']
        val(194,'median',x.median());val(194,'count',len(x))
    if year==2022:val(199,'count',len(d[(d.region==a)&(d.depth_m<=10)&(d.temperature>29)]))
    if year==2023:
        for j,reg in enumerate([a,b]):
            val(195,'mean',d.loc[(d.region==reg)&(d.time.dt.month==7)&(d.depth_m<=12),'salinity'].mean(),k=j)
        t=d[(d.region==b)&d.pressure.between(70,80)]
        for j,median in enumerate(t.groupby((t.time.dt.month%12)//3).temperature.median()):val(198,'median',median,k=j)
yr,temp,_=max(by,key=lambda x:x[1])
val(191,'year',yr);val(191,'mean',temp);val(191,'mean',s.loc[(s.region==a)&(s.year==yr)&s.pressure.between(75,85),'doxy'].mean(),1)
for j,(y,_,temp) in enumerate(sorted(by,key=lambda x:x[2])[:3]):val(192,'year',y,k=j);val(192,'mean',temp,k=j)
val(193,'maximum',s.loc[(s.region==a)&(s.year==2020)&s.pressure.between(350,600),'doxy'].max())
val(196,'floats',s.loc[(s.region==b)&(s.year==2020)&s.ph.notna(),'platform'].nunique())
x=s.loc[(s.region==a)&(s.year==2024)&(s.depth_m>300),['nitrate','doxy']].dropna()
val(197,'nitrate vs doxy',x.nitrate.corr(x.doxy));val(197,'count',len(x))
for j,reg in enumerate([b,a]):val(200,'median',s.loc[(s.region==reg)&(s.year==2025)&s.pressure.between(95,105),'nitrate'].median(),j)
Path('reports/evaluation/holdout.json').write_text(json.dumps(out,default=float,indent=1))
