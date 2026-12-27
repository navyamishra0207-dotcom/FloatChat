import pandas as pd,json,math
d=pd.read_parquet('Data/processed/incois_clean.parquet',columns=['region','time','depth_m','pressure','temperature','salinity'])
d=d[d.time.dt.year.isin([2022,2023])].copy();d['period']=d.time.dt.strftime('%Y-%m')
for i in (1,2):
 a=json.load(open(f'reports/answer_check_{i}.json',encoding='utf8'))
 print(a['query'],len(a['sources']))
 for r in a['result']['rows']:
    if i==1:
        v=r['variable']
        x=d.loc[(d.time.dt.year==2022)&d.depth_m.between(100,200)&(d.region==r['region'].upper().replace(' ','_')),v]
        y=x[x.between(*( (5,35) if v=='temperature' else (20,42) ))]
        print(r['region'],v,len(y),y.mean(),len(x)-len(y),r['excluded_count'])
    else:
        x=d.loc[(d.period==r['period'])&(d.region=='BAY_OF_BENGAL')&d.pressure.between(95,105),'temperature']
        y=x[x.between(5,35)]
        print(r['period'],len(y),y.mean())
    assert len(y)==r['count'] and (math.isclose(y.mean(),r['mean'],abs_tol=1e-5) if len(y) else r['mean'] is None)

import re,pymupdf
from build_knowledge_base import chunks,KB
for i in (1,2):
    response=json.load(open(f'reports/answer_check_{i}.json',encoding='utf8'))
    answer=response['answer']
    rows=response['result']['rows']
    if i==1:
        assert {(r['variable'],r['region']) for r in rows}=={(v,g) for v in ('temperature','salinity') for g in ('Arabian Sea','Bay of Bengal')}
    else:
        assert {r['period'] for r in rows}=={f'2023-{m:02}' for m in range(1,13)}
        assert all(r['period'] in answer for r in rows if r['count']<30)
    citations=re.findall(r'\[(\d+)\]',answer)
    assert citations
    for number in set(citations):
        hit=response['sources'][int(number)-1]
        assert hit['url'].startswith('https://')
        with pymupdf.open(KB/hit['source']) as doc:
            body=' '.join(chunks(doc[hit['page']-1].get_text(),size=50000,overlap=0))
            for quote in hit['evidence']:
                assert quote in body
    print('Verified PDF evidence',i,len(citations))
