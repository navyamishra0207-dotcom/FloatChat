"""Recompute historical results with column masks and pandas, independently of DuckDB."""
from pathlib import Path
import pandas as pd,numpy as np,gsw,json
from analytics import run,Task
import qc_policy
def main():
    qc_policy.adjusted.set(True);qc_policy.local_checks.set(True)
    root=Path('Data/processed')
    results=[]
    for name in ['prof','Sprof']:
        bio=name=='Sprof'
        fields=['temperature','salinity'] if not bio else ['doxy','chlorophyll','bbp700','ph','nitrate']
        cols=['platform','profile_index','level_index','year','region','pressure','latitude','longitude','depth_m','position_qc','time_qc','pressure_qc','temperature','salinity','temperature_spike','salinity_spike','temperature_qc','salinity_qc']
        if bio:cols.extend(fields+[v+'_qc' for v in fields])
        frames=[]
        for partition in ['historical','adjusted']:
            df=pd.read_parquet(root/partition/(name+'_checked.parquet'),columns=cols,filters=[('depth_m','>=',195),('depth_m','<=',205),('region','=','ARABIAN_SEA'),('year','>=',2017),('year','<=',2020)])
            frames.append(df)
        d=pd.concat(frames,ignore_index=True)
        assert not d.duplicated(['platform','profile_index','level_index']).any()
        d=d[(d.position_qc==1)&(d.time_qc==1)&(d.pressure_qc==1)].copy()
        temp=(d.temperature_qc==1)&(d.temperature_spike!=1)&d.temperature.between(np.where(d.depth_m<=200,5,3),35)
        salt=(d.salinity_qc==1)&(d.salinity_spike!=1)&d.salinity.between(20,42)
        sa=gsw.SA_from_SP(d.salinity.astype(float),d.pressure,d.longitude,d.latitude)
        ct=gsw.CT_from_t(sa,d.temperature,d.pressure)
        masks={'temperature':temp,'salinity':salt}
        if bio:
            for v in fields:masks[v]=(d[v+'_qc']==1)&(d[v].ge(0) if v!='ph' else d[v].notna())
            sat=gsw.O2sol(sa,ct,d.pressure,d.longitude,d.latitude)
            d['oxygen_sat']=100*d.doxy/sat;d['aou']=sat-d.doxy
            for v in ['oxygen_sat','aou']:fields.append(v);masks[v]=temp&salt&masks['doxy']
        else:
            d['ct']=ct;d['sigma0']=gsw.sigma0(sa,ct)
            for v in ['ct','sigma0']:fields.append(v);masks[v]=temp&salt
        for v in fields:
            t=Task(variables=[v],regions=['Arabian Sea'],depth=200,start='2017-01-01',end='2020-12-31')
            row=run([t])[0]['outputs'][0]['rows'][0]
            x=d.loc[masks[v],v].dropna().astype(float)
            assert len(x)==row['count'],(v,len(x),row['count'])
            if len(x):np.testing.assert_allclose(row['mean'],x.mean(),rtol=2e-7)
            else:assert row['mean'] is None
            results.append(dict(variable=v,count=len(x),mean=row['mean']))
            print(results[-1],flush=True)
    for v in ['sst','heat100','pycnocline','thermocline','halocline','mld']:
        rows=run([Task(variables=[v],regions=['Bay of Bengal'],start='2017-01-01',end='2020-12-31',group_by=['year'])])[0]['outputs'][0]['rows']
        assert [r['year'] for r in rows]==[2017,2018,2019,2020] and min(r['count'] for r in rows)>0
        if v=='sst':assert all(r['count']==12 for r in rows)
        print(v,'coverage OK',flush=True)
    Path('reports/v6_cross_partition.json').write_text(json.dumps(results,indent=2))
if __name__=='__main__':main()

