"""Independent expected intent and pandas checks. No application imports."""
from pathlib import Path
import json,re,sys,math
import pandas as pd
import numpy as np

def load(name):
    return [json.loads(l) for l in Path('reports/V10_'+name+'.jsonl').read_text(encoding='utf8').splitlines()]

def verify(label):
    rows=[]
    for group in ['dev','holdout']:
        cases=load(label+'_'+group)
        items=json.load(open('tests/fixtures/v10_'+group+'.json'))
        assert len(cases)==sum(map(len,items))
        for row in cases:
            i,j=map(int,row['id'].split('.'))
            assert row['q']==items[i][j]['q']
            r=row['reply']
            c=row['category']
            check=dict(group=group,id=row['id'],category=c,issues=[],seconds=r.get('elapsed_s'),calls=r.get('calls'),sources=len(r['sources']))
            issues=check['issues']
            if not r.get('answer') or r.get('error'):issues.append('exception')
            if r.get('calls'):issues.append('unexpected API call')
            if 'Gemini is unavailable' in r['answer'] or 'couldn’t check the research library' in r['answer']:issues.append('route miss')
            if c in ('unsupported','ambiguous') and r['result']:issues.append('unsafe computation')
            if c in ('numeric','typo','followup','conversation','graph','mixed','statistics') and not r['result']:issues.append('missing calculation')
            if c in ('science','concept','premise','mixed') and not r['sources']:issues.append('no scientific evidence')
            if c=='graph' or row['q'].startswith('Plot those'):
                if not r.get('graph_only') or not r['result'] or r['result'][0]['outputs'][0]['result_id']!=prior:issues.append('graph mismatch')
            if r['result']:prior=r['result'][0]['outputs'][0].get('result_id')
            for k,h in enumerate(r['sources'],1):
                if f'[{k}]' not in r['answer'] or not h.get('url','').startswith('https://') or not h.get('evidence') or not all(' '.join(q.split()) in ' '.join(h['text'].split()) for q in h['evidence']):issues.append('citation')
            e=row['expect']
            if c=='mixed':
                e=dict(v=['temperature','salinity','doxy','nitrate','chlorophyll'][(i-80)%5],z=18+(i-80)*13,unit='m',stat='mean')
            if c=='typo':e=dict(**e,z=31+(i-100)*31,unit='m',stat='mean',region=['Arabian Sea','Bay of Bengal'][i%2])
            if e:check.update(expect=e,actual=r['result'][0]['outputs'][0]['rows'] if r['result'] else [])
            rows.append(check)
    for v in sorted({r['expect']['v'] for r in rows if 'expect' in r}):
        group=[r for r in rows if r.get('expect',{}).get('v')==v]
        core=v in ['salinity','temperature']
        cols=['depth_m','region','pressure','pressure_qc','time_qc','position_qc',v,v+'_qc']+([v+'_spike'] if core else [])
        data=pd.read_parquet('Data/processed/adjusted/'+('prof' if core else 'Sprof')+'_checked.parquet',columns=cols,filters=[('pressure','<=',600.)])
        mask=data.filter(regex='_qc$').eq(1).all(axis=1)&data[v].notna()
        if v=='temperature':
            z=data.depth_m
            mask&=data.temperature_spike.ne(1)&data[v].between(np.select([z<=50,z<=200,z<=500],[10,5,3],1),35)
        elif v=='salinity':mask&=data.salinity_spike.ne(1)&data[v].between(20,42)
        elif v not in ('ph','nitrate'):mask&=data[v].ge(0)
        data=data[mask]
        for case in group:
            e=case['expect']
            z=data.depth_m if e['unit']=='m' else data.pressure
            selected=data[z.between(e['z']-5,e['z']+5)]
            actual=case.pop('actual')
            target={}
            for reg in ([e['region']] if 'region' in e else ['Arabian Sea','Bay of Bengal']):
                key=reg.upper().replace(' ','_')
                x=selected.loc[selected.region.eq(key),v].astype('float64')
                target[key]=dict(n=len(x),estimate=float(x.agg(e['stat'])) if len(x) else None)
                returned=next((a for a in actual if a.get('region',key)==key),{})
                if returned.get('count',0)!=len(x) or len(x) and not math.isclose(target[key]['estimate'],returned.get(e['stat'],math.nan),abs_tol=.00001):case['issues'].append('numeric mismatch')
            case['target']=target
        print(v,len(group),flush=True)
        del data
    from collections import Counter
    print(Counter(i for r in rows for i in r['issues']))
    Path('reports/V10_checks_'+label+'.json').write_text(json.dumps(rows,indent=1))
if __name__=='__main__':verify(sys.argv[1])
