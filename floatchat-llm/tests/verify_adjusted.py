"""Cross-check Argo results against pandas and original NetCDF values."""
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from netCDF4 import Dataset
from analytics import ROOT,run,Task
from build_adjusted import cache,NAMES
from pydantic import ValidationError
import qc_policy

def verify():
    assert qc_policy.adjusted_ready()
    qc_policy.local_checks.set(True)
    for bad in [dict(variables=['temperature; delete']),dict(variables=['ph'],start='2028-01-01'),dict(variables=['doxy'],conditions=[dict(variable='salinity',op='or',value=0)])]:
        try:Task(**bad)
        except ValidationError:continue
        raise AssertionError(bad)
    for name,v in NAMES.items():
        table='prof' if v in ['temperature','salinity','pressure'] else 'Sprof'
        cols=['source_file','profile_index','level_index',v,v+'_qc']
        for batch in pq.ParquetFile(ROOT/(table+'_checked.parquet')).iter_batches(columns=cols):
            d=batch.to_pandas()
            d=d[d[v+'_qc']==1]
            if d.empty:continue
            x=d.iloc[len(d)//2]
            with Dataset(cache/x.source_file) as nc:
                i,j=x.profile_index,x.level_index
                assert nc[name+'_ADJUSTED'][i,j]==x[v]
                assert nc[name+'_ADJUSTED_QC'][i,j]==b'1'
            break
        else:raise AssertionError(v)
    print('NetCDF checks passed',flush=True)
    inverse=[]
    yearly=[]
    cols='temperature pressure depth_m region year temperature_qc pressure_qc time_qc position_qc temperature_spike'.split()
    for batch in pq.ParquetFile(ROOT/'prof_checked.parquet').iter_batches(columns=cols,batch_size=300000):
        d=batch.to_pandas()
        keep=d[[v for v in cols if v.endswith('_qc')]].eq(1).all(axis=1)&d.temperature_spike.ne(1)
        d=d[keep&d.temperature.between(np.select([d.depth_m<=50,d.depth_m<=200,d.depth_m<=500],[10,5,3],default=1),35)]
        inverse.append(d.loc[d.temperature.between(14.9,15.1),'depth_m'])
        yearly.append(d.loc[d.pressure.between(95,105),['year','region','temperature']])
    depth=pd.concat(inverse)
    df=pd.concat(yearly)
    print('Pandas',len(depth),depth.quantile([0,.25,.5,.75,1]),len(df),flush=True)
    a,b=run([Task(kind='inverse',variables=['temperature'],target=15),Task(variables=['temperature'],pressure=100,group_by=['year','region'])])
    row=a['outputs'][0]['rows'][0]
    assert row['count']==len(depth) and np.isclose(row['median'],depth.median())
    groups=df.groupby(['year','region']).temperature
    assert len(b['outputs'][0]['rows'])==len(groups)==14
    for row in b['outputs'][0]['rows']:
        g=groups.get_group((row['year'],row['region']))
        assert len(g)==row['count'] and np.isclose(g.mean(),row['mean'])
    print('Verified 15 C and 14 annual means',flush=True)
if __name__=='__main__':verify()
