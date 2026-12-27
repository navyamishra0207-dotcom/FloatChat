from pathlib import Path
import pandas as pd,numpy as np,json
import pyarrow.parquet as pq
root=Path('Data/processed/adjusted')
def verified(d):
    return d.time_qc.eq(1)&d.position_qc.eq(1)&d.pressure_qc.eq(1)
def reference():
    keep=[]
    for b in pq.ParquetFile(root/'prof_checked.parquet').iter_batches(columns='time_qc position_qc pressure_qc temperature_qc temperature_spike temperature depth_m region'.split(),batch_size=500000):
        d=b.to_pandas()
        z=d.depth_m
        t=d.temperature
        good=verified(d)&d.temperature_qc.eq(1)&d.temperature_spike.ne(1)&t.between(np.select([z<=50,z<=200,z<=500],[10,5,3],default=1),35)
        keep.append(d.loc[good&(z.between(20,30)|z.between(495,505)|t.between(14.9,15.1)),['region','depth_m','temperature']])
    d=pd.concat(keep,ignore_index=True)
    out={}
    for depth in [25,500]:
        x=d[(d.depth_m-depth).abs()<=5]
        out[str(depth)]=x.assign(temperature=x.temperature.astype(float)).groupby('region').temperature.agg(['size','mean']).to_dict('index')
    x=d[d.temperature.between(14.9,15.1)]
    out['inverse']=x.groupby('region').depth_m.agg(['size','median']).to_dict('index')
    out['inverse']['ALL']=dict(size=len(x),median=x.depth_m.median())
    d=pd.read_parquet(root/'Sprof_checked.parquet')
    x=d.loc[verified(d)&d.region.eq('BAY_OF_BENGAL')&d.year.eq(2025)&d.depth_m.gt(200)&d.nitrate_qc.eq(1)&d.doxy_qc.eq(1)&d.doxy.ge(0)&d.nitrate.ge(0)]
    out['correlation']=dict(size=len(x),r=x.nitrate.corr(x.doxy),floats=x.platform.nunique(),start=str(x.time.min()),end=str(x.time.max()))
    return out
if __name__=='__main__':
    r=reference()
    Path('reports/guide_test/reference.json').write_text(json.dumps(r,default=float))
    print(r)
