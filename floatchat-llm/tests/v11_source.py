"""Trace retained levels and QC back to NetCDF. Recalculate TEOS-10 variables."""
from pathlib import Path
import netCDF4 as nc
import json,numpy as np,pyarrow.parquet as pq,gsw
from collections import Counter
root=Path('Data/processed/adjusted')
files={p.name:p for p in Path('Data/argo_qc').rglob('*.nc')}
stats=Counter()
errors=[]
for table in ['prof','Sprof']:
    seen=set()
    for b in pq.ParquetFile(root/(table+'_checked.parquet')).iter_batches(batch_size=60000):
        df=b.to_pandas()
        for name,x in df.groupby('source_file'):
            if name in seen or name not in files:continue
            seen.add(name)
            with nc.Dataset(files[name]) as ds:
                for field,key in [('pressure','PRES'),('salinity','PSAL'),('temperature','TEMP'),('doxy','DOXY'),('ph','PH_IN_SITU_TOTAL'),('nitrate','NITRATE'),('bbp700','BBP700'),('chlorophyll','CHLA')]:
                    if field not in x:continue
                    good=x[x[field+'_qc'].eq(1)]
                    if good.empty:continue
                    y=good.iloc[np.linspace(0,len(good)-1,min(5,len(good)),dtype=int)]
                    for _,r in y.iterrows():
                        pos=int(r.profile_index),int(r.level_index)
                        raw=key+'_ADJUSTED'
                        if raw not in ds.variables or ds[raw][pos]!=r[field] or ds[raw+'_QC'][pos]!=b'1':
                            errors.append((name,field,pos))
                        stats[field]+=1
            if len(seen)>=15:break
        if len(seen)>=15:break
    stats[table+'_files']=len(seen)
errors_max={}
for batch in pq.ParquetFile(root/'Sprof_derived.parquet').iter_batches(batch_size=50000):
    d=batch.to_pandas().dropna(subset=['oxygen_sat','aou','sigma0','ct']).iloc[::50]
    if d.empty:continue
    p,x,y,t,s,o=[d[k].to_numpy(float) for k in ('pressure','longitude','latitude','temperature','salinity','doxy')]
    sa=gsw.SA_from_SP(s,p,x,y)
    ct=gsw.CT_from_pt(sa,gsw.pt0_from_t(sa,t,p))
    sat=gsw.O2sol(sa,ct,p,x,y)
    for k,v in dict(ct=ct,sigma0=gsw.rho(sa,ct,0)-1000,aou=sat-o,oxygen_sat=100*o/sat).items():
        errors_max[k]=max(errors_max.get(k,0),float(np.max(np.abs(d[k].to_numpy()-v))))
    stats['derived_levels']+=len(d)
out=dict(checked=stats,mismatches=errors,max_abs=errors_max)
Path('reports/V11_source_checks.json').write_text(json.dumps(out,indent=2))
print(stats,len(errors),errors_max)
assert not errors and errors_max and max(errors_max.values())<.0001

