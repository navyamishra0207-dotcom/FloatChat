"""Independent data and source checks for the ten fixed cases in complex_live."""
import math,json,re
from pathlib import Path
import pandas as pd
import numpy as np
import pymupdf
from build_knowledge_base import KB,chunks
from complex_live import OUT,QUESTIONS

A,B='ARABIAN_SEA','BAY_OF_BENGAL'
T,S,O='temperature','salinity','doxy'
def expected():
    for oxygen in (False,True):
        cols=['time','region','pressure','depth_m']+([O] if oxygen else [T,S])
        f='doxy_clean' if oxygen else 'incois_clean'
        d=pd.read_parquet('Data/processed/'+f+'.parquet',columns=cols)
        t=d.time
        y=t.dt.year
        z=d.depth_m
        p=d.pressure
        sea=d.region
        if oxygen:
            yield 2,d.loc[(sea==A)&(y==2022)&z.between(300,700)&(d.doxy<20),O]
            yield 8,{s:d.loc[(sea==s)&(y==2021)&p.between(195,205),O] for s in (A,B)}
            continue
        temp=d.temperature.where((d.temperature<=35)&(d.temperature>=np.select([z<=50,z<=200,z<=500],[10,5,3],default=1)))
        salt=d.salinity.where(d.salinity.between(20,42))
        yield 1,{s:salt[(sea==s)&(y==2021)&z.between(0,30)] for s in (A,B)}
        mask=(sea==B)&(y==2022)&p.between(7,13)
        yield 3,{f'2022-{m:02}':salt[mask&(t.dt.month==m)] for m in range(1,13)}
        yield 4,{(s,v):x[(sea==s)&(y==2020)&p.between(490,510)] for s in (A,B) for v,x in [(T,temp),(S,salt)]}
        yield 5,{str(i):temp[(sea==A)&(y==i)&z.between(50,100)] for i in range(2020,2025)}
        yield 6,salt[(sea==B)&(y==2021)&t.dt.month.between(6,9)&z.between(0,50)&(temp>28)]
        yield 7,temp[(sea==B)&(y==2023)&z.between(0,50)]
        yield 9,z[(sea==A)&(y==2022)&temp.between(14.8,15.2)]
        yield 10,{(B,v):x[(sea==B)&(y==2022)&(t.dt.month==10)&z.between(20,80)] for v,x in [(T,temp),(S,salt)]}

def audit(n,expected):
    data=json.loads((OUT/f'{n}.json').read_text(encoding='utf8'))
    assert data['question']==QUESTIONS[n-1] and not data['errors'],data['errors']
    a=data['response']
    r=a['result']
    if n in (1,8):
        actual={x['region'].upper().replace(' ','_'):x for x in r['rows']} if 'rows' in r else r
    elif n in (3,5):actual={x['period']:x for x in r['rows']}
    elif n in (4,10):actual={(x['region'].upper().replace(' ','_'),x['variable']):x for x in r['rows']}
    else:actual={'all':r};expected={'all':expected}
    assert set(expected)==set(actual),(list(expected),list(actual))
    summary=[]
    for key,series in expected.items():
        s=series.dropna().astype(float)
        row=actual[key]
        vals={'count':len(s),'mean':s.mean()}
        if n in (2,6,9): vals.update(minimum=s.min(),maximum=s.max(),median=s.median())
        if n==7:vals=dict(count=len(s),value=s.max(),tie_count=(s==s.max()).sum())
        if n in (3,5):vals.update(min=s.min(),max=s.max())
        for k,v in vals.items():
            assert (row[k] is None if pd.isna(v) else math.isclose(row[k],v,abs_tol=1e-6)),(key,k,row[k],v)
        summary.append(f"{key} {len(s)} {vals.get('value',vals.get('median',s.mean()) if n==9 else s.mean()):.4f}")
    print(n,'numeric OK',*summary)
    if n in (1,2,3,5,6,8):assert data['chart'],'chart absent'
    if n in (3,5):
        for x in r['rows']:
            if x['count']<30:assert x['period'] in a['answer']
    if n==9:assert 'thermocline' in a['answer'].lower() and 'gradient' in a['answer'].lower()
    from research import focus_of,missing_processes
    gaps=missing_processes(focus_of(data['question']),a['answer'].split('**Scientific context**')[-1].split('Insufficient verified coverage')[0])
    assert not gaps,gaps
    cited=re.findall(r'\[(\d+)\]',a['answer'])
    assert cited,'no citations'
    for i in set(cited):
        h=a['sources'][int(i)-1]
        assert h['url'].startswith('https://') and h.get('evidence')
        if h['page']:
            with pymupdf.open(KB/h['source']) as pdf:
                text=pdf[h['page']-1].get_text()
        else:text=(KB/h['source']).read_text(encoding='utf8')
        body=' '.join(chunks(text,50000,0))
        for quote in h['evidence']:assert quote in body,(i,quote)
    print(n,'source OK',len(cited))
if __name__=='__main__':
    failures=[]
    for n,s in expected():
        try:audit(n,s)
        except Exception as e:print(n,'FAIL',repr(e));failures.append(n)
    if failures:raise SystemExit(1)
