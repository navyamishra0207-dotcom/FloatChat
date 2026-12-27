"""Check 19 additional fields against their stored products independently of generated plans."""
import os,json
os.environ['GEMINI_API_KEY']=''
from pathlib import Path
from llm_engine import FloatChat
from conversation_engine import Conversation
import qc_policy
import numpy as np,pandas as pd
from planner import ALIASES
qc_policy.adjusted.set(True)
b=FloatChat()
base=Path('Data/processed/adjusted')
fields={v:k for k,v in ALIASES.items()}
cases={'environment':['wind','wind_u','wind_v','rain','latent','sensible','oisst'],'ersst':['sst'],'diagnostics':['mld','thermocline','halocline','pycnocline','heat100'],'prof_derived':['ct','sigma0'],'Sprof_derived':['oxygen_sat','aou'],'prof_checked':['pressure','depth_m']}
with open('reports/V10_fields.jsonl','w',encoding='utf8') as out:
    for source,vs in cases.items():
        filters=[('year','=',2022),('region','=','ARABIAN_SEA')]
        if 'derived' in source:filters.extend([('depth_m','>=',95.),('depth_m','<=',105.)])
        x=pd.read_parquet(base/(source+'.parquet'),filters=filters)
        if source=='diagnostics':x=x[x.screened]
        if source not in ('environment','ersst'):
            x=x[x.position_qc.eq(1)&x.time_qc.eq(1)&x.pressure_qc.eq(1)]
        if 'derived' in source:
            x=x[x.temperature_qc.eq(1)&x.salinity_qc.eq(1)&x.temperature.between(5,35)&x.salinity.between(20,42)&x.temperature_spike.ne(1)&x.salinity_spike.ne(1)]
            if source.startswith('S'):x=x[x.doxy_qc.eq(1)&x.doxy.ge(0)]
        for v in vs:
            if source=='environment':vals=x.loc[x.field==v,'value']
            elif source=='ersst':vals=x.groupby('time')[['sst','latitude']].apply(lambda df:np.average(df.sst.astype(float),weights=np.cos(np.radians(df.latitude.astype(float)))))
            else:vals=x[v]
            vals=vals.dropna().astype(float)
            b.conversation=Conversation()
            b.last_response=None
            b.responses={}
            q='Mean '+fields[v]+' in the Arabian Sea in 2022'+(' at 100 m' if 'derived' in source else '')
            r=b.ask(q)
            o=r['result'][0]['outputs'][0] if r['result'] else {}
            row=o.get('rows',[{}])[0]
            passed=o.get('variable')==v and row.get('count')==len(vals) and (not len(vals) or np.isclose(vals.mean(),row['mean'],atol=1e-5,rtol=1e-7))
            print(v,bool(passed),len(vals),row.get('count'),r['answer'][:44],flush=True)
            print(json.dumps(dict(q=q,v=v,passed=bool(passed),expected_n=len(vals),expected_mean=vals.mean() if len(vals) else None,answer=r['answer'],query=r['query'],calls=r.get('calls'))),file=out,flush=True)
        del x
