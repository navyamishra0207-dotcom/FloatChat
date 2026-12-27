"""Independent cell-weighted checks and sampled GDAC source reconciliation."""
from pathlib import Path
import json,math,duckdb,gsw
from netCDF4 import Dataset,num2date
import numpy as np,pandas as pd

BASE=Path('Data/processed')
ENV=Path('Data/environment')
def grids():
    table=pd.read_parquet(BASE/'adjusted/environment.parquet')
    assert len(table)==18364 and table.duplicated(['field','time','region']).sum()==0
    with Dataset(ENV/'sst2005.nc') as d:
        water=np.isfinite(d['sst'][:].filled(np.nan)).any(0)
        y,x=d['lat'][:].data,d['lon'][:].data
    rows=[]
    for field,key in dict(wind_u='uwnd',wind_v='vwnd',latent='lhtfl',sensible='shtfl',rain='precip',wind='uwnd',oisst='sst').items():
        with Dataset(ENV/({'wind':'wind_u','oisst':'sst2008'}.get(field,field)+'.nc')) as d:
            t=d['time']
            for i in [0,59,len(t)//2,365 if field=='oisst' else 251]:
                day=str(num2date(t[i],t.units))[:10]
                a=d[key][i].astype(float)
                if field=='wind':
                    with Dataset(ENV/'wind_v.nc') as v:a=np.sqrt(a**2+v['vwnd'][i].astype(float)**2)
                for area,left,right,north in [('ARABIAN_SEA',50,78,25),('BAY_OF_BENGAL',78,96.01,23)]:
                    values=[];weights=[]
                    lon=d['lon'][:].data
                    ix=[min(range(len(x)),key=lambda j:abs(float(x[j])-o)) for o in lon]
                    for r,lat in enumerate(d['lat'][:].data):
                        if not 5<=lat<=north:continue
                        iy=min(range(len(y)),key=lambda j:abs(float(y[j])-lat))
                        for k,o in enumerate(lon):
                            if left<=o<right and water[iy,ix[k]] and not np.ma.is_masked(a[r,k]) and np.isfinite(a[r,k]):
                                values.append(float(a[r,k]))
                                weights.append(math.cos(math.radians(float(lat))))
                    val=np.average(values,weights=weights)
                    q=table[(table.field==field)&(table.time==pd.Timestamp(day,tz='UTC'))&(table.region==area)].iloc[0]
                    assert q.cells==len(values) and abs(q.value-val)<5e-5,(field,area,q.value,val,q.cells,len(values))
                    rows.append(dict(field=field,date=day,region=area,cells=len(values),absolute_error=abs(q.value-val)))
    return rows
def argo():
    out=[]
    with duckdb.connect(config={'threads':2,'memory_limit':'750MB'}) as db:
        for folder in ['historical','adjusted']:
            for name,v in dict(PRES='pressure',TEMP='temperature',PSAL='salinity',DOXY='doxy',NITRATE='nitrate',PH_IN_SITU_TOTAL='ph',CHLA='chlorophyll',BBP700='bbp700').items():
                table='prof' if name in ('TEMP','PSAL','PRES') else 'Sprof'
                path=BASE/folder/(table+'_checked.parquet')
                data=db.execute(f"""select * from (select source_file,profile_index,level_index,{v},pressure,depth_m,latitude,longitude,region,year
                from read_parquet(?) where {v}_qc=1 and pressure_qc=1 and position_qc=1 and time_qc=1)
                using sample reservoir(8 rows) repeatable(29)""",[str(path)]).fetchall()
                for source,i,j,val,p,z,lat,lon,region,year in data:
                    file=Path('Data/argo_qc')/source
                    if not file.exists():file=Path('Data/historical')/source
                    with Dataset(file) as d:
                        assert d[name+'_ADJUSTED'][i,j]==val and d[name+'_ADJUSTED_QC'][i,j]==b'1'
                        assert d['PRES_ADJUSTED'][i,j]==p and d['PRES_ADJUSTED_QC'][i,j]==b'1'
                        assert d['LATITUDE'][i]==lat and d['LONGITUDE'][i]==lon
                        assert num2date(d['JULD'][i],d['JULD'].units).year==year
                        assert abs(gsw.p_from_z(-z,lat)-p)<1e-5
                        assert 50<=lon<=96 and 5<=lat<=(25 if lon<78 else 23)
                        assert (region=='BAY_OF_BENGAL')==(lon>=78)
                out.append(dict(partition=folder,variable=v,verified=len(data)))
                print(out[-1],flush=True)
    return out
if __name__=='__main__':
    report=dict(grids=grids(),argo=argo())
    Path('reports/v6_source_checks.json').write_text(json.dumps(report,indent=2))

