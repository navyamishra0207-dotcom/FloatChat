"""Independent aggregate audit. Inputs come from frozen intent fields, never the generated plan."""
from pathlib import Path
import json,sys,math,collections
import pandas as pd
import numpy as np
import pyarrow.parquet as pq
import gsw
root=Path('Data/processed/adjusted')
def expected():
    cases=[]
    for group in ['dev','holdout']:
        for i,c in enumerate(json.loads(Path(f'tests/fixtures/v11_{group}.json').read_text())):
            if c[0]['expect']:cases.append(dict(group=group,id=f'{i}.0',**c[0]['expect']))
    return cases
def compute():
    cases=expected()
    checks={}
    for v in sorted({c['v'] for c in cases}):
        core=v in ['temperature','salinity']
        path=root/('prof_checked.parquet' if core else 'Sprof_checked.parquet')
        group=[c for c in cases if c['v']==v]
        values=[[] for _ in group]
        cols=['region','pressure','depth_m','latitude','pressure_qc','time_qc','position_qc',v,v+'_qc']+([v+'_spike'] if core else [])
        error=0
        if v=='doxy':cols+=['platform','profile_index']
        oxygen=[]
        for batch in pq.ParquetFile(path).iter_batches(columns=cols,batch_size=250000):
            x=batch.to_pandas()
            z=x.depth_m
            mask=x.filter(regex='_qc$').eq(1).all(axis=1)&x[v].notna()
            if v=='temperature':
                mask&=x.temperature_spike.ne(1)&x.temperature.between(np.select([z<=50,z<=200,z<=500],[10,5,3],1),35)
                y=x[mask].iloc[::100]
                if len(y):error=max(error,float(np.nanmax(np.abs(y.depth_m+gsw.z_from_p(y.pressure.astype(float),y.latitude.astype(float))))))
            if v=='salinity':mask&=x.salinity_spike.ne(1)&x.salinity.between(20,42)
            if v=='doxy':oxygen.append(x[mask&z.between(195,205)])
            if v in ('doxy','chlorophyll','bbp700'):mask&=x[v].ge(0)
            x=x[mask]
            for c,acc in zip(group,values):
                level=x.depth_m if c['unit']=='m' else x.pressure
                y=x[level.between(c['z']-5,c['z']+5)]
                acc.extend(y.loc[y.region.eq(c['region'].upper().replace(' ','_')),v].tolist())
        for c,acc in zip(group,values):
            c.update(n=len(acc),estimate=float(getattr(np,c['stat'])(acc)) if acc else None)
        if v=='temperature':checks['max_absolute_depth_discrepancy_m_every_100th_retained_in_batch']=error
        for region,x in (pd.concat(oxygen).groupby('region') if oxygen else []):
            y=x[x.doxy>=0].copy()
            y['doxy']=y.doxy.astype(float)
            checks[region]=dict(qc1=len(x),excluded=len(x)-len(y),before=x.doxy.astype(float).mean(),reading=y.doxy.mean(),profile=y.groupby(['platform','profile_index']).doxy.mean().mean(),float=y.groupby('platform').doxy.mean().mean())
        print(v,len(group),flush=True)
    Path('reports/V11_reference.json').write_text(json.dumps(dict(cases=cases,checks=checks),indent=2))
if __name__=='__main__':
    if '--compute' in sys.argv:compute()
    ref=json.loads(Path('reports/V11_reference.json').read_text())
    print(ref['checks'])
    results={}
    for label in sys.argv[1:]:
        if label.startswith('--'):continue
        for g in ['dev','holdout']:
            path=Path(f'reports/V11_{label}_{g}.jsonl')
            if not path.exists():continue
            for r in map(json.loads,path.read_text(encoding='utf8').splitlines()):
                results[g,r['id']]=r
    for c in ref['cases']:
        item=results.get((c['group'],c['id']))
        if not item:continue
        items=item['reply']['result']
        o=items[0]['outputs'][0] if items else {}
        row=(o.get('rows') or [{}])[0]
        c.update(returned=row.get(c['stat']),actual_count=row.get('count'))
        c['pass']=bool(items and o.get('variable')==c['v'] and row.get('count',0)==c['n'] and (not c['n'] or math.isclose(c['estimate'],row[c['stat']],abs_tol=1e-5)))
        if not c['pass']:print(c)
    print(collections.Counter(c.get('pass') for c in ref['cases']))
    Path('reports/V11_numbers_'+sys.argv[-1]+'.json').write_text(json.dumps(ref,indent=2))
