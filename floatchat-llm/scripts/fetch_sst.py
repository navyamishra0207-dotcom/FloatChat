"""Download NOAA PSL ERSSTv5, retain only regional monthly ocean grid cells."""
import requests,numpy as np,pandas as pd,netCDF4 as nc
from pathlib import Path
URL='https://psl.noaa.gov/thredds/fileServer/Datasets/noaa.ersst.v5/sst.mnmean.nc'
def build():
    r=requests.get(URL,timeout=120)
    r.raise_for_status()
    with nc.Dataset('sst.nc',memory=r.content) as ds:
        t=ds['time']
        time=nc.num2date(t[:],t.units)
        lat,lon=np.meshgrid(ds['lat'][:],ds['lon'][:],indexing='ij')
        valid=(lat>=5)&(lat<=np.where(lon<78,25,23))&(lon>=50)&(lon<=96)
        print(ds.title,ds['sst'].units)
        frames=[]
        for idx,dt in enumerate(time):
            if 2019<=dt.year<=2025:
                x=ds['sst'][idx].filled(np.nan)
                m=valid&np.isfinite(x)&(x>-4)&(x<42)
                frames.append(pd.DataFrame(dict(time=pd.Timestamp(dt.year,dt.month,1,tz='UTC'),year=dt.year,latitude=lat[m],longitude=lon[m],sst=x[m],region=np.where(lon[m]<78,'ARABIAN_SEA','BAY_OF_BENGAL'))))
        assert len(frames)==84
        df=pd.concat(frames,ignore_index=True)
        print(df.groupby('region').sst.agg(['size','min','max']))
        df.to_parquet('Data/processed/adjusted/ersst.parquet',index=False)
if __name__=='__main__':build()
