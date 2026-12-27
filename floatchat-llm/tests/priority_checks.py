"""Review unfamiliar measurements, resampling, memory, and offline science."""
import json, os
from pathlib import Path
from unittest.mock import patch
import numpy as np
import pandas as pd
import qc_policy
from llm_engine import FloatChat
from priority_live import questions
from science_language import clean
from planner import make_plan

def check_reference(r):
    result,=r['result']
    t=result['plan']
    o,=result['outputs']
    v=o['variable']
    axis='depth_m' if 'depth' in t else 'pressure'
    z=t.get('depth',t.get('pressure'))
    base='Sprof' if v in ['doxy','nitrate','ph'] else 'prof'
    year=int(t['start'][:4]) if 'start' in t else None
    filters=[(axis,'>=',z-5),(axis,'<=',z+5)]
    if year:filters.append(('year','=',year))
    cols=[v,v+'_qc',axis,'region','platform','time_qc','position_qc','pressure_qc']
    if v=='salinity':cols+=['salinity_spike']
    d=pd.read_parquet('Data/processed/adjusted/'+base+'_checked.parquet',columns=list(set(cols)),filters=filters)
    d=d[(d[[c for c in cols if c.endswith('_qc')]]==1).all(axis=1)]
    if v=='salinity':d=d[d.salinity.between(20,42)&d.salinity_spike.ne(1)]
    else:d=d[d[v]>=0]
    d[v]=d[v].astype(float)
    assert len(o['rows'])==d.region.nunique()
    for row in o['rows']:
        x=d[d.region==row['region']]
        stat=t['statistic']
        np.testing.assert_allclose(row[stat],getattr(x[v],stat)(),rtol=1e-6)
        assert len(x)==row['count']
        if 'sampling' in o:
            a=o['sampling']['regions'][row['region']]
            g=x.groupby('platform')[v]
            np.testing.assert_allclose(a['float_mean'],g.mean().mean())
            np.testing.assert_allclose(a['largest_share'],g.size().max()/len(x))
            assert a['floats']==g.ngroups
            if g.ngroups<10:assert a['interval'] is None
            else:assert a['interval'][0]<=a['interval'][1]
    return o

if __name__=='__main__':
    qc_policy.adjusted.set(True)
    with patch.dict(os.environ,{'GEMINI_API_KEY':''}):
        bot=FloatChat()
    assert bot.offline
    out=[]
    def ask(q):
        r=bot.ask(q)
        print(q,r['calls'],r['answer'][:650],flush=True)
        assert not r['calls']
        out.append(dict(question=q,response=r))
        return r
    first=ask('Compare mean salintiy in both seas at 137 m in 2021 with 95% confidence intervals')
    assert 'sampling' in check_reference(first)
    for q in ['Explain coastal upweling','Explain ocean acidificaton','What is coastal hypoxia?']:
        assert ask(q)['sources']
    b=ask('What about at 275 dbar?')
    assert b['result'][0]['plan']['pressure']==275 and b['result'][0]['plan']['start']=='2021-01-01'
    check_reference(b)
    c=ask('Compare oxygen in both seas at 425 dbar in 2024')
    check_reference(c)
    audit=ask('How reliable is that difference?')
    assert 'sampling' in check_reference(audit)
    back=ask('Go back to the first comparison and repeat it for 2023')
    t=back['result'][0]['plan']
    assert (t['variables'],t['depth'],t['start'])==(['salinity'],137,'2023-01-01')
    check_reference(back)
    bias=ask('Could uneven sampling bias this?')
    assert 'sampling' in check_reference(bias)
    sparse=ask('Compare nitrate in both seas at 175 dbar in 2022 with uncertainty')
    check_reference(sparse)
    assert not ask('Explain the effect of lunar cheese on Martian oceans')['sources']
    Path('reports/priority/offline.json').write_text(json.dumps(out,ensure_ascii=False),encoding='utf8')
