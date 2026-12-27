"""Independently check point calculations from the adjusted Parquet files."""
import json
from pathlib import Path
from types import SimpleNamespace
import pandas as pd
import numpy as np
from conversation_engine import Conversation
from assistant_engine import answer
from test_measurement_language import FIELDS
import qc_policy

def reference(v,axis,z,region):
    coords=['depth_m','pressure','pressure_qc','position_qc','time_qc','region']
    base='Sprof' if v in ('doxy','nitrate','chlorophyll','bbp700','ph','aou','oxygen_sat') else 'prof'
    derived=v in ('aou','oxygen_sat','ct','sigma0')
    cols=set(coords+[v])
    needs=(['temperature','salinity']+(['doxy'] if base=='Sprof' else [])) if derived else [v]
    for field in needs:
        if field in coords:continue
        cols.update([field,field+'_qc'])
        if field in ('temperature','salinity'):cols.add(field+'_spike')
    path=Path('Data/processed/adjusted')/(base+('_derived' if derived else '_checked')+'.parquet')
    d=pd.read_parquet(path,columns=sorted(cols),filters=[(axis,'>=',z-5),(axis,'<=',z+5),('region','=',region)])
    d=d[(d[[c for c in cols if c.endswith('_qc')]]==1).all(axis=1)]
    for field in needs:
        if field=='temperature':
            lo=np.select([d.depth_m<=50,d.depth_m<=200,d.depth_m<=500],[10,5,3],default=1)
            d=d[d.temperature.between(lo,35)&d.temperature_spike.ne(1)]
        elif field=='salinity':d=d[d.salinity.between(20,42)&d.salinity_spike.ne(1)]
        elif field in ('chlorophyll','doxy','nitrate','bbp700'):d=d[d[field]>=0]
    return d[v].dropna().astype(float)

if __name__=='__main__':
    qc_policy.adjusted.set(True)
    qc_policy.local_checks.set(True)
    bot=SimpleNamespace(conversation=Conversation(),calls=0)
    report=[]
    for i,(v,names) in enumerate(FIELDS.items()):
        for j,(axis,unit,z,place,area) in enumerate([('depth_m','meteres',1050,'Arabian Sea','ARABIAN_SEA'),
             ('pressure','decibars',[0,20,125,350,750,1200,1675,2000][i%8],'BoB','BAY_OF_BENGAL')]):
            q=f'Could you tell me the {names[1-j]} in {place} at {z}{unit}?'
            r=answer(bot,q)
            assert r['calls']==0 and '10.17882/42182' in r['answer']
            out,=r['result'][0]['outputs']
            row,=out['rows']
            x=reference(v,axis,z,area)
            assert v==out['variable'] and len(x)==row['count'],(q,v,len(x),row['count'])
            if len(x):np.testing.assert_allclose(row['mean'],x.mean(),rtol=1e-8,atol=1e-10)
            else:assert 'No matching' in r['answer'] and row['mean'] is None
            report.append(dict(question=q,answer=r['answer'],count=len(x),mean=row['mean']))
            print(v,z,unit,len(x),flush=True)
    Path('reports/measurement_check.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
    print('Passed',len(report))
