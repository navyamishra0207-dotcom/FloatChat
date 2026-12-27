"""NOAA PSL subsets, UTC. Aggregate at native cadence, no synthetic dates."""
from v6_sources import ENV,DATA,digest
from netCDF4 import Dataset,num2date

import pandas as pd,numpy as np,json

FIELDS={'wind_u':('uwnd','m/s',-100,100),'wind_v':('vwnd','m/s',-100,100),
        'latent':('lhtfl','W/m^2',-1500,1500),'sensible':('shtfl','W/m^2',-1500,1500),
        'rain':('precip','mm/day',0,500),'oisst':('sst','degC',-3,45)}

def read(name):
    path=ENV/(name+'.nc')
    meta=json.loads(path.with_suffix('.nc.json').read_text())
    if digest(path)!=meta['sha256']:raise ValueError('File changed '+name)
    field='oisst' if name.startswith('sst') else name
    key,unit,low,high=FIELDS[field]
    with Dataset(path) as ds:
        v=ds[key]
        if v.units!=unit or v.dimensions!=('time','lat','lon'):raise ValueError((name,v.units,v.dimensions))
        y,x=np.meshgrid(ds['lat'][:].data,ds['lon'][:].data,indexing='ij')
        t=ds['time']
        dates=pd.to_datetime([str(dt)[:10] for dt in num2date(t[:],t.units)],utc=True)
        values=v[:].filled(np.nan).astype(float)
        valid=(dates.year>=2005)&(dates.year<=2025)
        dates,values=dates[valid],values[valid]
        expected=(pd.date_range(name[-4:]+'-01-01',name[-4:]+'-12-31',tz='UTC') if field=='oisst'
                  else pd.date_range('2005-01-01','2025-12-01',freq='MS',tz='UTC'))
        if not dates.equals(expected) or not np.all(np.diff(x[0])>0):raise ValueError('Unexpected dates/grid '+name)
        if np.any(np.isfinite(values)&((values<low)|(values>high))):raise ValueError('Investigate extreme '+name)
        return dates,y,x,values

def early_ersst():
    p=ENV/'ersst_early.nc'
    if digest(p)!=json.loads(p.with_suffix('.nc.json').read_text())['sha256']:raise ValueError('ERSST checksum')
    rows=[]
    with Dataset(p) as ds:
        if ds['sst'].units!='degC':raise ValueError('Expected degC')
        t=ds['time']
        y,x=np.meshgrid(ds['lat'][:].data,ds['lon'][:].data,indexing='ij')
        for i,dt in enumerate(num2date(t[:],t.units)):
            if not 2005<=dt.year<=2018:continue
            v=ds['sst'][i].filled(np.nan)
            m=(x>=50)&(x<=96)&(y>=5)&(y<=np.where(x<78,25,23))&np.isfinite(v)&(v>-4)&(v<42)
            rows.append(pd.DataFrame(dict(time=pd.Timestamp(dt.year,dt.month,1,tz='UTC'),year=dt.year,latitude=y[m],longitude=x[m],sst=v[m],region=np.where(x[m]<78,'ARABIAN_SEA','BAY_OF_BENGAL'))))
    frame=pd.concat(rows,ignore_index=True)
    if frame.duplicated(['time','latitude','longitude']).any() or frame.groupby('region').time.nunique().min()!=168:raise ValueError('ERSST coverage')
    out=DATA/'processed'/'historical'/'ersst.parquet'
    out.parent.mkdir(exist_ok=True)
    frame.to_parquet(out.with_suffix('.building'),index=False)
    out.with_suffix('.building').replace(out)

def build():
    early_ersst()
    out=[]
    t0,y0,x0,a=read('sst2005')
    ocean=np.isfinite(a).any(axis=0)

    def average(field,dates,y,x,values,source):
        if field=='oisst':
            if not np.array_equal(y,y0) or not np.array_equal(x,x0):raise ValueError('SST grid changed')
            marine=ocean
        else:
            # Use the first (southern/western) coordinate on an exact tie.
            iy=np.abs(y[...,None]-y0[:,0]).argmin(axis=-1)
            ix=np.abs(x[...,None]-x0[0]).argmin(axis=-1)
            marine=ocean[iy,ix]
        for region,mask in [('ARABIAN_SEA',(x>=50)&(x<78)&(y>=5)&(y<=25)),
                            ('BAY_OF_BENGAL',(x>=78)&(x<=96)&(y>=5)&(y<=23))]:
            mask=mask&marine
            w=np.cos(np.deg2rad(y[mask].astype(np.float64)))
            valid=np.isfinite(values[:,mask])
            denom=valid@w
            if (denom<=0).any() or not mask.any():raise ValueError('No valid cells')
            avg=(np.where(valid,values[:,mask],0)@w)/denom
            out.append(pd.DataFrame(dict(time=dates,region=region,year=dates.year,field=field,value=avg,
                source_file=source,cells=valid.sum(axis=1),available_weight=denom/w.sum())))
    for year in range(2005,2026):
        name=f'sst{year}'
        average('oisst',*read(name),name+'.nc')
    for name in ('rain','latent','sensible','wind_u','wind_v'):
        d,y,x,a=read(name)
        average(name,d,y,x,a,name+'.nc')
        if name=='wind_u':u=(d,y,x,a)
        if name=='wind_v':
            if not all(np.array_equal(m,n) for m,n in zip(u[:3],(d,y,x))):raise ValueError('Unpaired winds')
            average('wind',d,y,x,np.hypot(u[3],a),'wind_u.nc + wind_v.nc')
    frame=pd.concat(out,ignore_index=True)
    if frame.duplicated(['field','region','time']).any() or not np.isfinite(frame.value).all():raise ValueError('Duplicate or invalid')
    dest=DATA/'processed'/'adjusted'/'environment.parquet'
    frame.to_parquet(dest.with_suffix('.building'),index=False)
    dest.with_suffix('.building').replace(dest)
    print(frame.groupby('field').agg({'value':['mean','size'],'cells':'min','available_weight':'min'}))

if __name__=='__main__':build()
