"""Independent Pandas calculation on prepared levels. No imports from the app."""
import sys,json,math
from pathlib import Path
import pandas as pd
import numpy as np
from functools import lru_cache
base=Path('Data/processed')
@lru_cache(maxsize=5)
def data(v,year,coordinate,level):
    if v=='rain':
        x=pd.read_parquet(base/'adjusted'/'environment.parquet')
        return x[x.field=='rain'].rename(columns={'value':'rain'})
    kind='prof' if v in ('temperature','salinity') else 'Sprof'
    cols=['region','year','time','platform','profile_index','level_index','depth_m','pressure','pressure_qc','time_qc','position_qc','pressure_mode',v,v+'_qc',v+'_mode']
    if kind=='prof':cols.append(v+'_spike')
    filters=[]
    if year:filters.append(('year','=',year))
    if level is not None:filters.extend([(coordinate,'>=',level-5),(coordinate,'<=',level+5)])
    df=pd.read_parquet(base/('historical' if year and year<2019 else 'adjusted')/(kind+'_checked.parquet'),columns=cols,filters=filters)
    ok=df.time_qc.eq(1)&df.position_qc.eq(1)&df.pressure_qc.eq(1)&df[v+'_qc'].eq(1)&df[v].notna()
    if v=='temperature':
        z=df.depth_m
        ok&=df.temperature_spike.ne(1)&df.temperature.le(35)&df.temperature.ge(np.select([z<=50,z<=200,z<=500],[10,5,3],1))
    elif v=='salinity':ok&=df.salinity_spike.ne(1)&df.salinity.between(20,42)
    elif v!='ph':ok&=df[v].ge(0)
    return df[ok].copy()
def check(o,t):
    v=o['variable']
    year=int(t['start'][:4]) if t.get('start') else None
    c='pressure' if 'pressure' in t else 'depth_m'
    x=data(v,year,c,t.get('pressure',t.get('depth')))
    if year:x=x[x.year==year]
    if t['regions']:x=x[x.region.isin([s.upper().replace(' ','_') for s in t['regions']])]
    if t.get('delayed'):x=x[(x[v+'_mode']=='D')&(x.pressure_mode=='D')]
    if t.get('common'):
        ym=x.time.dt.strftime('%Y-%m')
        x=x[x.groupby(ym).region.transform('nunique')==2]
    if t.get('crossing'):
        x=x.sort_values(['platform','profile_index','depth_m','level_index'])
        prev=x.groupby(['platform','profile_index'])[['level_index','depth_m',v]].shift()
        a=x[v].astype(float)-t['target']
        b=prev[v].astype(float)-t['target']
        dz=x.depth_m-prev.depth_m
        z=x.depth_m.where(a.abs()<1e-6,(x.depth_m-a*dz/(a-b)).where((a*b<0)&(dz>0)&(dz<=25)&(prev.level_index-x.level_index).abs().eq(1)))
        z=z.groupby([x.platform,x.profile_index]).agg('min' if t['crossing']=='shallowest' else 'max').dropna()
        r=next(row for row in o['rows'] if row['region']=='ALL')
        assert len(z)==r['count'] and math.isclose(z.median(),r['median'],abs_tol=1e-5)
        return 1
    groups=t['group_by']
    assert len(o['rows'])==(x.groupby(groups).ngroups if groups else 1)
    for row in o['rows']:
        a=x
        for g in groups:a=a[a[g]==row[g]]
        assert len(a)==row['count']
        if a.empty:continue
        values=a[v].astype(float)
        w=t['weighting']
        if w=='profile':values=values.groupby([a.platform,a.profile_index]).mean()
        if w=='float':values=values.groupby(a.platform).mean()
        assert math.isclose(values.mean(),row['mean'],abs_tol=1e-6),(values.mean(),row['mean'])
    return len(o['rows'])
def main():
    turns=rows=0
    for line in Path('reports/V8_'+sys.argv[1]+'.jsonl').read_text(encoding='utf8').splitlines():
        d=json.loads(line);r=d['response']
        if not r['result']:continue
        for task in r['result']:
            for o in task['outputs']:
                try:rows+=check(o,task['plan'])
                except Exception:
                    print('Failed',d['id'],d['q'])
                    raise
        turns+=1
    print('Verified',turns,'numerical turns and',rows,'output groups (including repeated graphs)')
if __name__=='__main__':main()
