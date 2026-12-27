"""GDAC A/D only. Never substitute raw values. Sprof provides co-located oxygen and CTD."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from netCDF4 import Dataset
import gsw
from fetch_qc import cache,root
OUT=root/'processed'/'adjusted'
OUT.mkdir(exist_ok=True)
EXTRA={'NITRATE':'nitrate','CHLA':'chlorophyll','PH_IN_SITU_TOTAL':'ph','BBP700':'bbp700'}
EXPECTED={'NITRATE':'micromole/kg','CHLA':'mg/m3','PH_IN_SITU_TOTAL':'dimensionless','BBP700':'m-1'}
NAMES={**EXTRA,'PRES':'pressure','TEMP':'temperature','PSAL':'salinity','DOXY':'doxy'}

def modes(ds,name):
    if 'PARAMETER_DATA_MODE' not in ds.variables:
        return ds['DATA_MODE'][:].filled(b' ')
    v=ds['STATION_PARAMETERS'][:].filled(b' ').copy()
    names=np.char.strip(v.view('S'+str(v.shape[-1])).reshape(v.shape[:2]))
    pm=ds['PARAMETER_DATA_MODE'][:].filled(b' ')
    loc=names==name.encode()
    return np.where(loc.sum(axis=1)==1,pm[np.arange(len(pm)),loc.argmax(axis=1)],b' ')

def extract(file,first_year=2019,last_year=2025):
    bgc=file.name.endswith('_Sprof.nc')
    wmo=int(file.stem.split('_')[0])
    with Dataset(file) as ds:
        if not ds['JULD'].units.startswith('days since 1950-01-01'):raise ValueError(file)
        if bgc and 'DOXY_ADJUSTED' in ds.variables and ds['DOXY_ADJUSTED'].units.lower().strip()!='micromole/kg':raise ValueError(file)
        t=pd.to_datetime(np.rint(ds['JULD'][:].filled(np.nan)*86400),unit='s',origin='1950-01-01',errors='coerce',utc=True)
        lat=ds['LATITUDE'][:].filled(np.nan)
        lon=ds['LONGITUDE'][:].filled(np.nan)
        valid=(t.year>=first_year)&(t.year<=last_year)&(lon>=50)&(lon<=96)&(lat>=5)&(lat<=np.where(lon<78,25,23))
        valid &= np.isin(modes(ds,'PRES'),[b'A',b'D'])
        if not valid.any():return None
        p=ds['PRES_ADJUSTED'][:].filled(np.nan)
        i,j=np.where(valid[:,None]&(p>=0)&(p<=2000))
        if not len(i):return None
        ids=ds['PLATFORM_NUMBER'][:].filled(b' ').copy().view('S8').reshape(-1)
        if not np.all(np.char.strip(ids[i])==str(wmo).encode()):raise ValueError(file)
        def qc(name):
            a=ds[name][:].filled(b' ').view('uint8').astype('int16')-48
            return np.where((a>=0)&(a<=9),a,-1).astype('int8')
        data=dict(platform=np.int64(wmo),cycle=ds['CYCLE_NUMBER'][:].filled(-1)[i].astype('int64'),
                  time=t[i],year=t.year.to_numpy()[i].astype('int32'),latitude=lat[i],longitude=lon[i],
                  region=np.where(lon[i]<78,'ARABIAN_SEA','BAY_OF_BENGAL'),source_file=file.name,
                  position_qc=qc('POSITION_QC')[i],time_qc=qc('JULD_QC')[i],profile_index=i,level_index=j)
        for name,v in NAMES.items():
            if not bgc and name not in ('PRES','TEMP','PSAL'):continue
            key=name+'_ADJUSTED'
            if key not in ds.variables:
                data[v]=np.full(len(i),np.nan,dtype='float32')
                data[v+'_mode']=np.full(len(i),' ',dtype='U1')
                data[v+'_qc']=np.full(len(i),-1,dtype='int8')
                data[v+'_error']=np.full(len(i),np.nan,dtype='float32')
                continue
            if name in EXTRA and ds[key].units.strip()!=EXPECTED[name]:raise ValueError((file,name,ds[key].units))
            if name in ('TEMP','PSAL','PRES') and ds[key].units.lower().strip()!=dict(TEMP='degree_celsius',PSAL='psu',PRES='decibar')[name]:
                raise ValueError((file,name,ds[key].units))
            mode=modes(ds,name)[i]
            ok=np.isin(mode,[b'A',b'D'])
            vals=ds[key][:].filled(np.nan)[i,j]
            data[v]=np.where(ok,vals,np.nan)
            data[v+'_mode']=mode.astype('U1')
            data[v+'_qc']=np.where(ok&np.isfinite(vals),qc(key+'_QC')[i,j],-1).astype('int8')
            data[v+'_error']=ds[key+'_ERROR'][:].filled(np.nan)[i,j]
        df=pd.DataFrame(data)
        df=df[df.cycle.ge(0)&(df[[*EXTRA.values(),"doxy"]].notna().any(axis=1) if bgc else df.temperature.notna()|df.salinity.notna())].copy()
        if not len(df):return None
        df['depth_m']=-gsw.z_from_p(df.pressure.values,df.latitude.values)
        if bgc:
            for k in ['time','latitude','longitude','pressure','time_qc','position_qc','pressure_qc']:
                df['doxy_'+k]=df[k]
            df['match_status']=np.where(df.temperature.notna()|df.salinity.notna(),'MATCHED','DOXY_ONLY')
        return df

def build(kind):
    files=[cache/n for n in json.loads((cache/'regional_files.json').read_text()) if n.endswith('_'+kind+'.nc')]
    missing=[f.name for f in files if not f.exists()]
    if missing:raise RuntimeError(missing)
    dest=OUT/(kind+'.parquet')
    tmp=dest.with_suffix('.tmp')
    writer=None
    try:
        for k,file in enumerate(files):
            if k%30==0:print(kind,k,file.name,flush=True)
            d=extract(file)
            if d is None:continue
            table=pa.Table.from_pandas(d,preserve_index=False)
            if writer is None:writer=pq.ParquetWriter(tmp,table.schema,compression='zstd')
            writer.write_table(table.cast(writer.schema))
    finally:
        if writer:writer.close()
    if writer is None:raise ValueError('No eligible observations')
    tmp.replace(dest)
    print(dest,pq.ParquetFile(dest).metadata.num_rows,flush=True)
if __name__=='__main__':
    import sys
    for kind in sys.argv[1:] or ['Sprof','prof']:build(kind)
