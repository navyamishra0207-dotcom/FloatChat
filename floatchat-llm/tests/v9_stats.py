"""Independent monthly series and sensitivity checks, including exact calendar lag gaps."""
import numpy as np
import pandas as pd
from analytics import Task,run,ROOT
import qc_policy
qc_policy.adjusted.set(True)
x=pd.read_parquet(ROOT/'Sprof_checked.parquet',columns=['time','depth_m','temperature','temperature_spike','temperature_qc','doxy','doxy_qc','pressure_qc','position_qc','time_qc','platform','region'])
ok=x.filter(regex='_qc$').eq(1).all(axis=1)
z=x.depth_m
x=x[ok & x.temperature_spike.ne(1) & x.temperature.between(np.select([z<=50,z<=200,z<=500],[10,5,3],1),35) & x.doxy.ge(0) & x.region.eq('ARABIAN_SEA')]
t=Task(variables=['temperature','doxy'],regions=['Arabian Sea'],kind='correlation')
out=run([t])[0]['outputs'][0]
assert len(x)==out['rows'][0]['count']
m=x[['temperature','doxy']].astype('float64').groupby(x.time.dt.strftime('%Y-%m')).mean()
m.index=pd.PeriodIndex(m.index,freq='M')
m=m.reindex(pd.period_range(m.index.min(),m.index.max(),freq='M'))
g=m.groupby(m.index.month)
a=(m-g.transform('mean')).where(g.transform('count')>=3)
assert len(out['monthly_diagnostics'])==7
for row in out['monthly_diagnostics']:
    lag=row['lag_months']
    for df,k,n in [(m,'raw_r','month_pairs'),(a,'anomaly_r','anomaly_pairs')]:
        pairs=pd.concat([df.temperature,df.doxy.shift(-lag)],axis=1).dropna()
        assert len(pairs)==row[n]
        assert np.isclose(pairs.corr().iloc[0,1],row[k],atol=1e-7)
    print('Matched monthly and anomaly correlations',lag)
x=pd.read_parquet(ROOT/'prof_checked.parquet',filters=[('depth_m','>=',95.),('depth_m','<=',105.)],columns=['salinity','salinity_qc','salinity_spike','pressure_qc','position_qc','time_qc','region','latitude','longitude','platform'])
x=x[x.filter(regex='_qc$').eq(1).all(axis=1)&x.salinity_spike.ne(1)&x.salinity.between(20,42)].copy()
x['salinity']=x.salinity.astype('float64')
out=run([Task(variables=['salinity'],depth=100.,group_by=['region'],weighting='grid')])[0]['outputs'][0]
for region,d in x.groupby('region'):
    a=out['sensitivity']['regions'][region]
    cell=d.groupby([np.floor(d.latitude),np.floor(d.longitude)]).salinity.mean()
    avg=np.average(cell,weights=np.cos(np.radians(cell.index.get_level_values(0).astype('float64')+.5)))
    assert np.isclose(a['grid'],avg,atol=1e-6)
    omissions=[d.loc[d.platform.ne(p),'salinity'].mean() for p in d.platform.unique()]
    assert np.allclose([min(omissions),max(omissions)],[a['omit_one_min'],a['omit_one_max']])
    print('Matched cell-weighted and omission estimates',region,len(cell))
