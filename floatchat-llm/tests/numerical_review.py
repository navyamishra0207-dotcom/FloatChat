"""Exercise the assistant with no network, recomputing expected values in pandas."""
from pathlib import Path
from types import SimpleNamespace
import json, numpy as np, pandas as pd
import qc_policy
from assistant_engine import answer
from conversation_engine import Conversation

def main():
    qc_policy.adjusted.set(True)
    qc_policy.local_checks.set(True)
    bot=SimpleNamespace(conversation=Conversation(),calls=0)
    root=Path('Data/processed/adjusted')
    out=[]
    def ask(q):
        print(len(out)+1,q,flush=True)
        r=answer(bot,q)
        assert r['calls']==0 and r['answer']
        out.append(dict(question=q,response=r))
        return r['result']
    def check(items,expected,stat='mean'):
        assert len(items)==len(expected)
        for result,(v,data) in zip(items,expected):
            o,=result['outputs']
            assert o['variable']==v and result['plan']['statistic']==stat
            rows=o['rows']
            assert len(rows)==data.region.nunique(),(rows,data.region.unique())
            for row in rows:
                x=data.loc[data.region.eq(row['region']),v] if 'region' in row else data[v]
                assert row['count']==len(x)>0,(row['count'],len(x))
                np.testing.assert_allclose(row[stat],getattr(x.astype(float),stat)(),rtol=2e-7)
    def good(d):
        return d[(d[['position_qc','time_qc','pressure_qc']]==1).all(axis=1)]
    d=good(pd.read_parquet(root/'Sprof_checked.parquet'))
    def at(v,z,axis='depth_m',year=None):
        return d[d[axis].between(z-5,z+5)&d[v+'_qc'].eq(1)&d[v].ge(0)&(True if year is None else d.year.eq(year))]
    oxy=at('doxy',200)
    check(ask('Compare dissolved oxygen at 200 meteres in BoB and AS'),[('doxy',oxy)])
    check(ask('graph that'),[('doxy',oxy)])
    check(ask('at 50 m depth'),[('doxy',at('doxy',50))])
    check(ask('And the Arabian Sea?'),[('doxy',at('doxy',50).query("region=='ARABIAN_SEA'"))])
    check(ask('What about 2024?'),[('doxy',at('doxy',50,year=2024).query("region=='ARABIAN_SEA'"))])
    check(ask('Compare oxygen at 200 and 500 metres in both seas'),[('doxy',at('doxy',z)) for z in (200,500)])
    check(ask('Mean oxygen between 200 and 500 metres in both seas'),[('doxy',d[d.depth_m.between(200,500)&d.doxy_qc.eq(1)&d.doxy.ge(0)])])
    for name,v in [('nitrate','nitrate'),('pH','ph'),('chlorophyll a','chlorophyll'),('bbp700','bbp700'),('O2','doxy')]:
        check(ask(f'Compare median {name} at a pressure of 100 decibars in both basins'),[(v,at(v,100,'pressure'))],'median')
    for name,v,lo,hi in [('oxygen','doxy',5,15),('chlorophyll','chlorophyll',0.1,0.4),('nitrate','nitrate',10,25),('pH','ph',7.8,8.1)]:
        r=ask(f'What depths have {name} between {lo} and {hi} in both seas?')
        x=d.loc[d[v+'_qc'].eq(1)&d[v].between(lo,hi)]
        rows=r[0]['outputs'][0]['rows']
        assert len(rows)==x.region.nunique()+1
        for row in rows:
            z=x.depth_m if row['region']=='ALL' else x.loc[x.region.eq(row['region']),'depth_m']
            assert row['count']==len(z)>0
            np.testing.assert_allclose(row['median'],z.median())
    cols='region time temperature salinity temperature_qc salinity_qc temperature_spike salinity_spike time_qc position_qc pressure_qc depth_m'.split()
    d=good(pd.read_parquet(root/'prof_checked.parquet',columns=cols,filters=[('depth_m','>=',20),('depth_m','<=',30)]))
    for v,low,high in [('temperature',10,35),('salinity',20,42)]:
        x=d[d[v+'_qc'].eq(1)&d[v+'_spike'].ne(1)&d[v].between(low,high)]
        check(ask(f'Compare {v} at the depth of 25 m in both seas'),[(v,x)])
        check(ask('What about July 2023?'),[(v,x[x.time.dt.month.eq(7)&x.time.dt.year.eq(2023)])])
    for q in ('mean oxygen at 200','temperature in 2030','mean nitrate at -50 m','temperature at 3000 m','what depths have oxygen between 4 and 8 mg/L'):
        assert not ask(q)
    Path('reports/mixed_review/numerical.json').write_text(json.dumps(out,ensure_ascii=False),encoding='utf8')
    print('PASS',len(out))
if __name__=='__main__':main()
