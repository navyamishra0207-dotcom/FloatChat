"""Verify rendered Plotly traces against a separate pandas aggregation."""
import json,base64,sqlite3,re,sys
from pathlib import Path
import numpy as np,pandas as pd
items=json.loads(Path('reports/demo_sequence.json').read_text(encoding='utf8'))
def array(x):
    return np.frombuffer(base64.b64decode(x['bdata']),dtype=x['dtype']) if isinstance(x,dict) else np.array(x)
cols='time region depth_m pressure salinity pressure_qc salinity_qc time_qc position_qc salinity_spike'.split()
df=pd.read_parquet('Data/processed/adjusted/prof_checked.parquet',columns=cols,filters=[('year','=',2024)])
df=df[df[[c for c in cols if c.endswith('_qc')]].eq(1).all(axis=1)&df.salinity_spike.ne(1)&df.salinity.between(20,42)]
assert df.time.dt.year.eq(2024).all()
for i,item in enumerate(items[:4]):
    r=item['r']
    assert item['charts']==i+1 and r['calls']==0
    assert 'https://doi.org/10.17882/42182' in r['answer'] and 'https://argo.ucsd.edu/data/how-to-use-argo-files/' in r['answer']
    traces=item['fig']['data']
    assert len(traces)==(1 if i==2 else 2)
    rows=r['result'][0]['outputs'][0]['rows']
    for trace in traces:
        assert trace['type']=='bar'
        region=trace['name'].upper().replace(' ','_')
        d=df[df.region==region]
        row,=[x for x in rows if x['region']==region]
        if i<2:
            z=[75,275][i]
            s=d[d.pressure.between(z-5,z+5)].salinity.astype(float)
            assert row['count']==len(s)
            np.testing.assert_allclose([row['mean'],array(trace['y'])[0]],s.mean(),rtol=1e-9)
            print(i+1,region,len(s),s.mean())
        else:
            s=d[d.salinity.between(34,35)].depth_m
            assert row['count']==len(s)
            np.testing.assert_allclose([row[k] for k in ('minimum','p25','median','p75','maximum')],s.quantile([0,.25,.5,.75,1]))
            bins=(s//25*25+12.5).value_counts().sort_index()
            np.testing.assert_allclose(array(trace['x']),bins.index)
            np.testing.assert_allclose(array(trace['y']),bins.values/len(s)*100)
            print(i+1,region,len(s),s.median(),len(bins))
if len(items)==5:
    r=items[4]['r']
    assert items[4]['charts']==4
    ids=set(map(int,re.findall(r'\[(\d+)\]',r['answer'])))
    assert ids
    db=sqlite3.connect('knowledge_index/search.db')
    norm=lambda s:re.sub(r'\W+','',s.lower())
    for i in sorted(ids):
        h=r['sources'][i-1]
        texts=[norm(x[0]) for x in db.execute('select body from docs where source=? and page is ? and url=?',(h['source'],h['page'],h['url']))]
        assert h['evidence'] and all(any(norm(q) in t for t in texts) for q in h['evidence'])
        print(i,h['url'],h.get('page'),h['evidence'])
    print(r['answer'])
