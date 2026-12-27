"""Attach QC from GDAC raw parameters. Never assign adjusted flags to raw observations."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from netCDF4 import Dataset
from fetch_qc import root,cache
D=root/'processed'
OUT=D/'official'
OUT.mkdir(exist_ok=True)
NAMES={'temperature':'TEMP','salinity':'PSAL','doxy':'DOXY'}
KEYS=['platform','cycle','time','pressure','latitude','longitude']
def flags(v):
    a=np.asarray(v.filled(b' ')).view('uint8').astype('int16')-48
    return np.where((a>=0)&(a<=9),a,-1).astype('int8')
def profile(file,variables):
    with Dataset(file) as nc:
        if not nc['JULD'].units.startswith('days since 1950-01-01'):raise ValueError(file)
        p=nc['PRES'][:].filled(np.nan)
        i,j=np.where(np.isfinite(p)&(p>=0)&(p<=2000))
        wmo=nc['PLATFORM_NUMBER'][:].filled(b' ').copy().view('S8').reshape(-1)
        if set(np.char.strip(wmo[i]))-{file.stem.split('_')[0].encode()}:raise ValueError(file)
        data=dict(pressure=p[i,j],cycle=nc['CYCLE_NUMBER'][:].filled(-1)[i],
                  sec=np.rint(nc['JULD'][:].filled(np.nan)[i]*86400),
                  latitude=nc['LATITUDE'][:].filled(np.nan)[i],
                  longitude=nc['LONGITUDE'][:].filled(np.nan)[i],
                  pressure_qc=flags(nc['PRES_QC'][:])[i,j],
                  position_qc=flags(nc['POSITION_QC'][:])[i],
                  time_qc=flags(nc['JULD_QC'][:])[i])
        for v in variables:
            name=NAMES[v]
            if name in nc.variables and name+'_QC' in nc.variables:
                data[v]=nc[name][:].filled(np.nan)[i,j]
                data[v+'_qc']=flags(nc[name+'_QC'][:])[i,j]
        frame=pd.DataFrame(data)
        if 'TEMP' in nc.variables:
            frame.attrs['resolution']=float(getattr(nc['TEMP'],'resolution',0))
        return frame

def match(local,official,variables):
    x=local.copy()
    x['sec']=(x.time-pd.Timestamp('1950-01-01',tz='UTC')).dt.total_seconds()
    x['idx']=x.index
    x.pressure=x.pressure.astype('float32')
    y=x.merge(official,on=['cycle','pressure'],suffixes=('','_gdac'))
    y=y[(abs(y.sec-y.sec_gdac)<=1)&(abs(y.latitude-y.latitude_gdac)<0.00001)&(abs(y.longitude-y.longitude_gdac)<0.00001)]
    for v in variables:
        if v+'_gdac' in y:
            same=y[v].astype('float32')==y[v+'_gdac']
            # Some INCOIS temperatures carry four decimals vs GDAC's 0.001 C.
            # Only permit a half-unit rounding difference with exact companion salinity.
            if v=='temperature' and 'salinity_gdac' in y and abs(official.attrs.get('resolution',0)-.001)<1e-8:
                rounding=(abs(y.temperature-y.temperature_gdac)<=.000502)&(y.salinity==y.salinity_gdac)
                y=y.assign(rounded_qc=(rounding&~same).astype('int8'))
                same=same|rounding
            y=y[y[v].isna() | same]
        else:
            y=y[y[v].isna()]
    y=y[~y.idx.duplicated(keep=False)].set_index('idx')
    for v in variables:
        if v+'_qc' in y:y.loc[y[v].isna(),v+'_qc']=-1
    return y.filter(regex='_qc$')

def write(df,name):
    dest=OUT/(name+'.parquet')
    tmp=dest.with_suffix('.tmp')
    df.to_parquet(tmp,index=False)
    tmp.replace(dest)

def build(name,kind,variables):
    df=pd.read_parquet(D/(name+'.parquet'))
    qc={v+'_qc':np.full(len(df),-1,dtype=np.int8) for v in ['pressure','position','time']+variables}
    if kind=="prof":qc["rounded_qc"]=np.zeros(len(df),dtype=np.int8)
    missing=[]
    for k,(wmo,g) in enumerate(df.groupby('platform')):
        file=cache/f'{wmo}_{kind}.nc'
        if not file.exists():
            missing.append(int(wmo));continue
        matched=match(g[KEYS+variables],profile(file,variables),variables)
        for col in matched:
            qc[col][matched.index]=matched[col].to_numpy()
        if k%25==0:print(name,k,len(g),len(matched),flush=True)
    report={'rows':len(df),'missing_files':missing}
    for col,values in qc.items():
        df[col]=values
        variable=col[:-3]
        valid=df[variable].notna() if variable in variables else np.ones(len(df),bool)
        report[col]={str(k):int(v) for k,v in df.loc[valid,col].value_counts().items()}
    print(report,flush=True)
    write(df,name)
    return report

def master():
    import pyarrow.parquet as pq,pyarrow as pa
    dest=OUT/'master_argo.parquet'
    tmp=dest.with_suffix('.tmp')
    writer=None
    try:
        for batch in pq.ParquetFile(D/dest.name).iter_batches(batch_size=200000):
            df=batch.to_pandas()
            for name,variables in [('incois_clean',['temperature','salinity']),('doxy_clean',['doxy'])]:
                key=KEYS+variables
                cols=[v+'_qc' for v in ['pressure','position','time']+variables]
                source=pd.read_parquet(OUT/(name+'.parquet'),columns=key+cols,filters=[('year','in',df.year.unique().tolist()),('region','in',df.region.unique().tolist())])
                source=source.drop_duplicates(key,keep=False).set_index(key)
                loc=df[key].copy()
                if name=='doxy_clean':
                    for v in ('pressure','latitude','longitude','time'):loc[v]=df['doxy_'+v]
                result=loc.join(source,on=key,validate='m:1')
                for col in cols:
                    target='doxy_'+col if name=='doxy_clean' and col!='doxy_qc' else col
                    df[target]=result[col].fillna(-1).astype('int8')
            table=pa.Table.from_pandas(df,preserve_index=False)
            if writer is None:writer=pq.ParquetWriter(tmp,table.schema)
            writer.write_table(table.cast(writer.schema))
    finally:
        if writer:writer.close()
    tmp.replace(dest)

if __name__=='__main__':
    import sys
    for name,kind,variables in [('incois_clean','prof',['temperature','salinity']),('doxy_clean','Sprof',['doxy'])]:
        if not sys.argv[1:] or name in sys.argv:
            report=build(name,kind,variables)
            (OUT/(name+'.json')).write_text(json.dumps(report,indent=2))
    if not sys.argv[1:] or 'master' in sys.argv:master()
