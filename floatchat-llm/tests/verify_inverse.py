"""Independent 15 degree reference using dictionaries keyed on each original profile sample."""
import json
from netCDF4 import Dataset
from pathlib import Path
import numpy as np
import pandas as pd
import query_engine as qe
from qc_policy import ROOT,OFFICIAL,official
files=ROOT.parent/'argo_qc'
def check():
    original=pd.read_parquet(ROOT/'incois_clean.parquet',columns=['region','temperature','salinity','time','latitude','longitude','pressure','platform','cycle','depth_m'])
    original=original[original.temperature.astype(float).between(14.899999,15.100001)]
    ref=[]
    for w,g in original.groupby('platform'):
        with Dataset(files/f'{w}_prof.nc') as d:
            p=d['PRES'][:].filled(np.nan)
            levels=np.where(np.abs(d['TEMP'][:].filled(np.nan)-15)<=.101)
            c=d['CYCLE_NUMBER'][:]
            seconds=np.rint(d['JULD'][:]*86400)
            pos=d['POSITION_QC'][:]
            time=d['JULD_QC'][:]
            la=d['LATITUDE'][:]
            lo=d['LONGITUDE'][:]
            t=d['TEMP'][:]
            s=d['PSAL'][:]
            tempqc=d['TEMP_QC'][:]
            pq=d['PRES_QC'][:]
            eps=.000502 if abs(float(getattr(d['TEMP'],'resolution',0))-.001)<1e-8 else 0
            profiles={}
            for i,j in zip(*levels):
                profiles.setdefault((c[i],p[i,j]),[]).append((i,j))
            for x in g.itertuples():
                candidates=[]
                for i,j in profiles.get((x.cycle,x.pressure),[]):
                    if abs(x.time.timestamp()+631152000-seconds[i])>1:continue
                    if abs(x.latitude-la[i])>=1e-5 or abs(x.longitude-lo[i])>=1e-5:continue
                    if not (np.isnan(x.salinity) or s[i,j]==x.salinity):continue
                    if not (x.temperature==t[i,j] or (s[i,j]==x.salinity and abs(x.temperature-float(t[i,j]))<=eps)):continue
                    candidates.append(all(v==b'1' for v in (pq[i,j],tempqc[i,j],pos[i],time[i])))
                if candidates==[True]:ref.append((x.region,x.depth_m))

    data=pd.DataFrame(ref,columns=['region','depth'])
    result=json.loads(Path('reports/temperature_15C.json').read_text(encoding='utf8'))['result']
    for region,row in [('ALL',result),*result['regions'].items()]:
        values=data.depth if region=='ALL' else data.depth[data.region==region]
        print(region,len(values),np.percentile(values,[25,50,75]))
        assert len(values)==row['count']
        np.testing.assert_allclose(np.percentile(values,[25,50,75]),[row['q1'],row['median'],row['q3']])
        if region!='ALL':
            bins=[b for b in result['histogram'] if b['region']==region]
            counts=np.histogram(values,bins=[b['start'] for b in bins]+[bins[-1]['end']])[0]
            assert counts.tolist()==[b['count'] for b in bins]
    review=result['spike_review']
    assert review['count']==1
    ex=review['examples'][0]
    with Dataset(files/f"{ex['platform']}_prof.nc") as d:
        i,j=np.argwhere((d['CYCLE_NUMBER'][:].filled(-1)[:,None]==ex['cycle'])&(d['PRES'][:].filled(-1)==ex['pressure']))[0]
        print('GDAC levels',d['PRES'][i,j-1:j+2],d['TEMP'][i,j-1:j+2],d['TEMP_QC'][i,j-1:j+2])
        np.testing.assert_allclose(d['TEMP'][i,j-1:j+2],[ex['shallower'],ex['temperature'],ex['deeper']])
    assert np.isclose(data.depth[data.depth!=ex['depth_m']].median(),review['median_without'])
    print('Direct profile and distribution checks passed')
if __name__=='__main__':check()
