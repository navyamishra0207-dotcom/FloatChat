"""Replay recorded model plans with fresh local computation. Verify against independent reference."""
from audit_twenty import ROOT,cases
from unittest.mock import patch
from types import SimpleNamespace
import assistant_engine as engine
from analytics import Plan
import numpy as np
import json,re,sys,sqlite3
from pathlib import Path
from rag import INDEX
from conversation_engine import Conversation
ref=json.loads((ROOT/'reference.json').read_text())
def verify(n,r):
    expected=ref.get(str(n))
    ops=[o for t in r['result'] for o in t['outputs']]
    rows=[row for o in ops for row in o['rows']]
    if n<=16 or n==20:
        assert '10.17882/42182' in r['answer']
        for o in ops:
            if any(row['count'] for row in o['rows']):
                assert o['files'] and all((Path('Data/argo_qc')/name).is_file() for name in o['files'])
    def compare(a,b):np.testing.assert_allclose(a,b,rtol=2e-6,atol=1e-9)
    if n==1:compare([[x['count'],x['floats'],x['months_observed']] for x in rows],expected)
    if n==2:compare([rows[0]['count'],rows[0]['median']],[expected[0],expected[2]])
    if n==3:assert not any(x['count'] for x in rows) and r['answer'].count('No matching')==1
    if n in [4,9,16]:
        col={4:'median',9:'p75',16:'mean'}[n]
        index={4:2,9:3,16:1}[n]
        compare(sorted([[x['count'],x[col]] for x in rows]),sorted([[x[0],x[index]] for x in expected]))
    if n in [5,6,10]:compare([rows[0]['count'],next(v for k,v in rows[0].items() if ' vs ' in k)],expected)
    if n in [7,8]:compare([[x['calendar_month'],x['mean' if n==7 else 'median']] for x in rows],[[int(k),v] for k,v in expected[0].items()])
    if n==11:
        point=ops[0]['points'][0]
        for key in ['platform','cycle','latitude','longitude','depth_m','reading']:compare(point[key],expected[0]['doxy' if key=='reading' else key])
        assert point['time'][:10]==expected[0]['time'][:10]
    if n==12:compare(rows[0]['count'],expected[0])
    if n==13:compare([rows[0]['count'],rows[0]['median']],[expected[0],expected[2]])
    if n in [14,15]:
        data={x['season']:x['mean' if n==14 else 'std'] for x in rows}
        compare([data[k] for k in ['DJF','MAM','JJA','SON']],list(expected[0].values()))
    if n==20:assert max(x['count'] for x in rows)==expected[0][0] and 'too few' in r['answer'] and '2019' in r['answer'] and '2025' in r['answer']
    if 16<=n<=19:
        citations=re.findall(r'\[(\d+)\]',r['answer'])
        assert citations
        with sqlite3.connect(INDEX) as db:
            for i in citations:
                h=r['sources'][int(i)-1]
                assert h['url'].startswith('https://') and h['evidence']
                texts=[x[0] for x in db.execute('select body from docs where source=? and page is ? and url=?',(h['source'],h['page'],h['url']))]
                norm=lambda s:re.sub(r'\W+','',s.lower())
                for quote in h['evidence']:assert any(norm(quote) in norm(t) for t in texts)
def replay(n):
    src=json.loads((ROOT/f'{n:02}.json').read_text(encoding='utf8'))
    original=src['response']
    q=src['question']
    plan=Plan.model_validate({k:v for k,v in original['query'].items() if k!='action'})
    for t in plan.tasks:engine.enforce_units(t,q)
    science=original['answer'].split('[Argo GDAC')[0].strip()
    if plan.tasks:
        science='\n\n'.join(line for line in science.split('\n\n') if re.search(r'\[\d+\]',line))
    with patch('assistant_engine.plan_question',return_value=plan),patch('research.research',return_value=(science,original['sources'])):
        result=engine.answer(SimpleNamespace(conversation=Conversation()),q)
    (ROOT/f'replay{n:02}.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    verify(n,result)
    print('PASS',n,flush=True)
if __name__=='__main__':
    for n in (list(map(int,sys.argv[1:])) or range(1,21)):replay(n)
