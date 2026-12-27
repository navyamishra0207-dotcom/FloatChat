"""Independent yearly reference using dictionaries keyed on each original profile sample."""
import json
from netCDF4 import Dataset
from pathlib import Path
import numpy as np
import pandas as pd
import query_engine as qe
from qc_policy import ROOT,OFFICIAL,official
files=ROOT.parent/'argo_qc'
def check():
    original=pd.read_parquet(ROOT/'incois_clean.parquet',filters=[('pressure','>=',95),('pressure','<=',105)])
    ref=[]
    for w,g in original.groupby('platform'):
        with Dataset(files/f'{w}_prof.nc') as d:
            p=d['PRES'][:].filled(np.nan)
            levels=np.where((p>=95)&(p<=105))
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
                if candidates==[True]:ref.append((x.region,str(x.year),x.temperature))
    expected=pd.DataFrame(ref,columns=['region','period','t']).groupby(['region','period']).t.agg(['mean','count'])
    live=json.loads(Path('reports/yearly_100dbar.json').read_text(encoding='utf8'))
    result=pd.DataFrame(live['result']['rows']).set_index(['region','period']).sort_index()
    assert expected.index.equals(result.index)
    assert (expected['count']==result['count']).all()
    np.testing.assert_allclose(expected['mean'],result['mean'],atol=1e-8)
    print('Verified direct GDAC counts and means',len(ref),len(original),result.excluded_count.sum(),result.qc_missing.sum())
    result.to_csv('reports/yearly_100dbar.csv')
    official.set(False)
    assert qe.time_series('temperature',frequency='yearly',pressure=100)['count'].sum()==29664
    official.set(True)
    for var,src in [('temperature','incois'),('salinity','incois'),('doxy','doxy')]:
        qcols=[x+'_qc' for x in ['pressure','time','position',var]]
        df=pd.read_parquet(OFFICIAL/f'{src}_clean.parquet',columns=qcols+[var,'year'])
        valid=df[qcols].eq(1).all(axis=1)&df[var].notna()
        print(var,int(valid.sum()),len(df))
        x=df.loc[valid&(df.year==2022),var].astype(float)
        for func in (qe.statistics,qe.advanced_statistics):
            r=func(var,year=2022)
            assert len(x)==r['count'] and (not len(x) or np.isclose(x.mean(),r['mean']))
    print('Legacy and official stats passed')
if __name__=='__main__':check()
