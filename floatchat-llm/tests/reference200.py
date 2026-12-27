"""Reference values generated independently of FloatChat planning, DuckDB and presentation."""
import json, numpy as np,pandas as pd,gsw
from pathlib import Path
from scipy import stats
base=Path('Data/processed/adjusted')
cases=json.load(open('tests/fixtures/cases.json'))
refs={}
def read(src,cols=None):
    return pd.read_parquet(base/(src+'.parquet'),columns=cols)
def qc(d):
    d=d[(d.time_qc==1)&(d.position_qc==1)&(d.pressure_qc==1)].copy()
    for v in ['temperature','salinity','ph','nitrate','bbp700','doxy','chlorophyll']:
        if v not in d:continue
        good=d[v+'_qc'].eq(1)
        if v=='temperature':good &= d.temperature.between(np.select([d.depth_m<=50,d.depth_m<=200,d.depth_m<=500],[10,5,3],default=1),35)&(d.temperature_spike!=1)
        elif v=='salinity':good &= d.salinity.between(20,42)&(d.salinity_spike!=1)
        elif v!='ph':good &= d[v]>=0
        d.loc[~good,v]=np.nan
    return d
def save():
    Path('reports/evaluation/expected.json').write_text(json.dumps(refs,indent=1,allow_nan=False,default=float))
def calc(c,d):
    v=c['v'];level=c['level']
    if level is not None:
        if c['u']=='top':d=d[d.depth_m<=level]
        else:d=d[(d.depth_m if c['u']=='m' else d.pressure).between(level-5,level+5)]
    if v in ('sigma0','ct','aou','oxygen_sat'):
        sa=gsw.SA_from_SP(d.salinity,d.pressure,d.longitude,d.latitude)
        ct=gsw.CT_from_t(sa,d.temperature,d.pressure)
        sol=gsw.O2sol(sa,ct,d.pressure,d.longitude,d.latitude)
        series={'sigma0':gsw.sigma0(sa,ct),'ct':ct}.get(v)
        if v=='aou':series=sol-d.doxy
        if v=='oxygen_sat':series=d.doxy*100/sol
    else:series=d[v]
    x=series.dropna().astype('float64')
    if len(x)==1 and c['stat']=='std':return [1,None]
    if not len(x):return [0,None]
    return [len(x),getattr(x,{'minimum':'min','maximum':'max'}.get(c['stat'],c['stat']))()]
profiles=['thermocline','halocline','mld','pycnocline','heat100']
bgc=['oxygen_sat','aou','doxy','bbp700','nitrate','ph','chlorophyll']
for source in ('ersst','diagnostics','Sprof_checked','prof_checked'):
    subset=[c for c in cases if c.get('v') and ('ersst' if c['v']=='sst' else 'diagnostics' if c['v'] in profiles else 'Sprof_checked' if c['v'] in bgc else 'prof_checked')==source]
    if source=='ersst':
        grid=read(source)
        d=grid.groupby(['year','region','time']).apply(lambda x:np.average(x.sst,weights=np.cos(np.deg2rad(x.latitude.astype(float)))),include_groups=False).rename('sst').reset_index()
    elif source=='diagnostics':
        d=read(source);d=d[d.screened]
    elif source=='prof_checked':
        d=None
    else:d=qc(read(source))
    for year in range(2019,2026):
        if d is None:
            cols='region pressure depth_m temperature salinity latitude longitude temperature_qc salinity_qc position_qc pressure_qc time_qc temperature_spike salinity_spike'.split()
            chunk=qc(pd.read_parquet(base/'prof_checked.parquet',columns=cols,filters=[('year','=',year)]))
        else:chunk=d[d.year==year]
        for region,frame in chunk.groupby('region'):
            for c in subset:
                if c['sea'].upper().replace(' ','_')!=region or c['year'] not in [year,None]:continue
                refs.setdefault(c['id'],{})[year]=calc(c,frame)
    save();print(source,len(refs),flush=True)
for i in range(81,111):
    r=refs[i];op=cases[i-1]['transform']
    x=np.array([k for k in r if r[k][0]])
    y=np.array([r[k][1] for k in x])
    if op=='trend':r['analysis']=dict(slope=np.polyfit(x,y,1)[0])
    elif op=='confidence':
        lo,hi=stats.t.interval(.95,len(y)-1,loc=np.mean(y),scale=stats.sem(y))
        r['analysis']=dict(low=lo,high=hi)
    elif op=='anomaly':r['analysis']=dict(baseline=np.mean(y))
    elif len(y) and x[0]==2019 and x[-1]==2025:r['analysis']=dict(change=(y[-1]-y[0])*(100/y[0] if op=='percent' else 1))
save()


