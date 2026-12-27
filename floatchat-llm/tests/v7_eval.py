"""Local evaluation. Log answers for review. No Gemini network calls."""
from pathlib import Path
from collections import Counter
from statistics import mean
import math,json,re,sys
import pandas as pd
import qc_policy
from conversation_engine import Conversation
from llm_engine import FloatChat
from v7_cases import cases

def inspect(c,r,df):
    errors=[]
    if r.get('calls'):errors.append('unexpected API')
    text=r['answer']
    if not text.strip() or 'Gemini is unavailable' in text:errors.append('routing')
    if c['category']=='unsupported':
        if r.get('result') or r.get('sources') or not r['query'].get('message'):errors.append('unsafe scope')
    if 'anchor' in c:
        if c['anchor'] not in text.split('**Scientific references**')[0].lower():errors.append('topic')
        ids={int(k) for k in re.findall(r'\[(\d+)\]',text)}
        if not ids or ids!=set(range(1,len(r['sources'])+1)):errors.append('references')
        for h in r['sources']:
            if not h['url'].startswith('https://') or not all(e in h['text'] for e in h['evidence']):errors.append('evidence')
    if 'field' in c:
        if not r.get('result'):return errors+['missing']
        out=r['result'][0]['outputs'][0]
        if out['variable']!=c['field']:return errors+['variable']
        if 'noaa.gov' not in text:errors.append('data source')
        t=r['result'][0]['plan']
        stat={'standard deviation':'std','75th percentile':'p75','25th percentile':'p25'}.get(c['stat'],c['stat'])
        key=stat
        if stat in ('p25','p75') and t['statistic']=='percentile':
            if t.get('percentile')!=float(stat[1:]):errors.append('wrong percentile')
            key='percentile'
        if t['statistic']!=key:errors.append('statistic')
        if c['category']=='graph' and not r.get('graph_only'):errors.append('chart')
        if c['category']=='uncertainty' and 'uncertainty' not in text.lower():errors.append('uncertainty')
        subset=df[(df.field==c['field'])&(df.year==c['year'])]
        if c.get('months'):subset=subset[subset.time.dt.month.isin(c['months'])]
        regions=['ARABIAN_SEA','BAY_OF_BENGAL'] if c['region']=='both seas' else [c['region'].upper().replace(' ','_')]
        if len(regions)>1 and '| Region |' not in text:errors.append('table')
        expected={}
        for region in regions:
            a=subset[subset.region==region]
            for month in (range(1,13) if c.get('monthly') else [0]):
                x=(a[a.time.dt.month==month] if month else a).value
                val={'p75':lambda:x.quantile(.75),'p25':lambda:x.quantile(.25),'maximum':x.max,'minimum':x.min}.get(stat,getattr(x,stat,None))()
                expected[region,month]=(len(x),val)
        for row in out['rows']:
            k=row.get('region',regions[0]),int(row.get('month','00')[-2:])
            n,v=expected.pop(k,(None,None))
            if row['count']!=n or row.get(key) is None or not math.isclose(v,row[key],abs_tol=1e-7):errors.append('value')
        if expected:errors.append('coverage')
    return list(set(errors))

def main():
    qc_policy.adjusted.set(True);qc_policy.local_checks.set(True)
    b=FloatChat();b.offline=True
    df=pd.read_parquet('Data/processed/adjusted/environment.parquet')
    rows=[]
    for i,c in enumerate(cases()):
        b.conversation=Conversation();b.last_response=None;b.responses={}
        r={}
        try:
            if 'prior' in c:b.ask(c['prior'])
            r=b.ask(c['q'])
            errors=inspect(c,r,df)
        except Exception as exc:errors=[type(exc).__name__]
        rows.append(dict(case=c,errors=errors,answer=r.get('answer','')))
        if len(rows)%50==0:print(len(rows),sum(bool(x['errors']) for x in rows),flush=True)
    dest=Path('reports/V8_regression.json' if '--v8' in sys.argv else 'reports/V7_TEST_RESULTS.json')
    if dest.exists():
        import time
        dest.rename(dest.with_suffix('.'+str(time.time_ns())+'.json'))
    dest.write_text(json.dumps(rows,indent=2,ensure_ascii=False),encoding='utf8')
    print(Counter(x['case']['category'] for x in rows if x['errors']))
    if any(x['errors'] for x in rows):sys.exit(1)
if __name__=='__main__':main()

