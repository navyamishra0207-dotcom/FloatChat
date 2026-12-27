from build_qc import *
d=pd.read_parquet(OUT/'incois_clean.parquet',filters=[('pressure_qc','=',-1)])
print(d.groupby('year').size(), d.groupby('platform').size().nlargest(8))
for w,g in d.groupby('platform'):
 if len(g)<5500:continue
 f=profile(cache/f'{w}_prof.nc',['temperature','salinity'])
 x=g.merge(f,on=['cycle','pressure'],suffixes=('','_g'))
 print(w,len(g),len(x),'same T,S',sum(x.temperature==x.temperature_g),sum(x.salinity==x.salinity_g),'delta t lat lon',[(round(a.abs().median(),6)) for a in [(x.time-pd.Timestamp('1950-01-01',tz='UTC')).dt.total_seconds()-x.sec,x.latitude-x.latitude_g,x.longitude-x.longitude_g]])
