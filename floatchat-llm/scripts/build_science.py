"""Derived Argo levels and profile diagnostics. Never replace source observations."""
import numpy as np
import gsw
import pyarrow as pa
import pyarrow.parquet as pq
from adjusted_inventory import ROOT

def derive(d,bio):
    sp,temp,p,x,y=[d[k].to_numpy(float) for k in ('salinity','temperature','pressure','longitude','latitude')]
    ok=np.isfinite(temp+sp)&(sp>0)&(temp>-3)&(temp<45)&(sp<50)
    sa=gsw.SA_from_SP(np.where(ok,sp,np.nan),p,x,y)
    ct=gsw.CT_from_t(sa,temp,p)
    d['sigma0']=gsw.sigma0(sa,ct)
    d['ct']=ct
    if bio:
        sat=gsw.O2sol(sa,ct,p,x,y)
        d['aou']=sat-d.doxy
        d['oxygen_sat']=100*d.doxy/sat
    return d

def diagnostics(d,checks):
    m=(d.temperature_qc==1)&(d.salinity_qc==1)&(d.pressure_qc==1)&(d.position_qc==1)&(d.time_qc==1)&np.isfinite(d.sigma0)
    if checks:
        lo=np.select([d.depth_m<=50,d.depth_m<=200,d.depth_m<=500],[10,5,3],default=1)
        m &= d.temperature.between(lo,35)&d.salinity.between(20,42)&(d.temperature_spike!=1)&(d.salinity_spike!=1)
    a=d[m & (d.depth_m<=330)]
    out=[]
    for idx,g in a.groupby('profile_index',sort=False):
        z,t,s,r,c=[g[k].to_numpy(float) for k in ('depth_m','temperature','salinity','sigma0','ct')]
        if len(z)<4 or z[0]>10 or z[-1]<100 or np.any(np.diff(z)<=0):continue
        dz=np.diff(z)
        mid=(z[1:]+z[:-1])/2
        good=(dz>=1)&(dz<=25)&(mid>=10)&(mid<=300)
        def peak(v):
            if not good.any():return np.nan
            slopes=np.where(good,v/dz,-np.inf)
            j=slopes.argmax()
            return mid[j] if slopes[j]>0 else np.nan
        mld=heat=np.nan
        deep=(z>10)&(z<=300)
        if deep.any() and dz[np.searchsorted(z,10)-1]<=15:
            zz=np.r_[10,z[deep]]
            rr=np.r_[np.interp(10,z,r),r[deep]]
            cross=np.flatnonzero(rr>=rr[0]+.03)
            if len(cross):
                j=cross[0]
                if np.diff(zz[:j+1]).max()<=25:
                    mld=np.interp(rr[0]+.03,rr[j-1:j+1],zz[j-1:j+1])
        if z[0]<=5 and np.max(dz[:np.searchsorted(z,100)])<=20:
            levels=np.r_[0,z[(z>0)&(z<100)],100]
            heat=np.trapezoid(np.interp(levels,z,c),levels)*1025*3991.86795711963/1e9
        out.append((idx,checks,mld,peak(-np.diff(t)),peak(abs(np.diff(s))),peak(np.diff(r)),heat))
    if not out:return
    import pandas as pd
    metrics=pd.DataFrame(out,columns=['profile_index','screened','mld','thermocline','halocline','pycnocline','heat100'])
    return a.drop_duplicates('profile_index').merge(metrics,on='profile_index')

def build():
    for table in ['Sprof','prof']:
        src=pq.ParquetFile(ROOT/(table+'_checked.parquet'))
        writers={}
        def emit(name,frame):
            if frame is None or frame.empty:return
            t=pa.Table.from_pandas(frame,preserve_index=False)
            file=ROOT/(name+'.building')
            if name not in writers:writers[name]=pq.ParquetWriter(file,t.schema,compression='zstd')
            writers[name].write_table(t.cast(writers[name].schema))
        try:
            for i in range(src.num_row_groups):
                d=derive(src.read_row_group(i).to_pandas(),table=='Sprof')
                emit(table+'_derived',d)
                if table=='prof':
                    for checks in [True,False]:emit('diagnostics',diagnostics(d,checks))
                if i%50==0:print(table,i,flush=True)
        finally:
            for w in writers.values():w.close()
        for name in writers:(ROOT/(name+'.building')).replace(ROOT/(name+'.parquet'))
if __name__=='__main__':build()
