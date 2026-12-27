"""Offline Streamlit sequences across calculation, graph, evidence and contextual edits."""
import os, json, re
os.environ['GEMINI_API_KEY']=''
from pathlib import Path
from streamlit.testing.v1 import AppTest
out=Path('reports/logs/science_chat.jsonl').open('w',encoding='utf8')

def chat(steps):
    a=AppTest.from_file(str(Path('app.py').resolve()),default_timeout=240).run()
    graph_id=None
    for q,expected,terms in steps:
        a.chat_input[0].set_value(q).run()
        assert not a.exception and not a.error,q
        r=a.session_state.messages[-1]['response']
        print(q,r['calls'],r['answer'][:93],flush=True)
        print(json.dumps(dict(q=q,answer=r['answer'],calls=r['calls'],refs=[s['url'] for s in r['sources']])),file=out,flush=True)
        assert not r['calls']
        assert all(w.lower() in r['answer'].lower() for w in terms),q
        if q=='What about the surface?':assert '200 ± 5' not in r['answer']
        if 's' in expected:
            assert r['sources'] and all((h.get('doi') or h['url']) in r['answer'] for h in r['sources'])
            assert all(h['spans'] and h['evidence'] for h in r['sources'])
        if 'g' in expected:
            assert r.get('graph_only') and a.get('plotly_chart')
            assert r['result'][0]['outputs'][0]['result_id']==graph_id
        if 'n' in expected:
            assert a.get('plotly_chart')
            graph_id=r['result'][0]['outputs'][0]['result_id']
        elif 'g' not in expected:assert not r['result']

chat([('Compare oxygen in both seas at 200 m','n',['200 ± 5']),
      ('Show the graph','g',['200 ± 5']),
      ('Why is there a difference?','s',['200 ± 5','microbes','cannot establish']),
      ('Why did the ranking change?','s',['float','9.144','9.193']),
      ('Could it be because of temperature?','s',['equilibrium','200 ± 5']),
      ('How does stratification affect this?','s',['mix downward','200 ± 5']),
      ('What role does the monsoon play?','s',['currents','200 ± 5']),
      ('Could sampling affect that contrast?','s',['float','200 ± 5']),
      ('Make it simpler','s',['float','200 ± 5']),
      ('Plot both side by side','g',['200 ± 5']),
      ('What about salinity?','n',['200 ± 5','salinity']),
      ('Explain the difference scientifically','s',['evaporation','200 ± 5'])])
chat([('Why does pH differ between the Arabian Sea and the Bay of Bengal?','s',['hydrogen','eddies']),
      ('What about nitrate?','s',['nitrate','uptake']),
      ('How about chlorophyll?','s',['fluorescence']),
      ('What about the monsoon?','s',['monsoon','shelf']),
      ('Why might oxygen saturation differ between both seas?','s',['equilibrium','percent'])])
chat([('Compare pH in both seas and explain why they differ','ns',['shared calendar months','carbon']),
      ('Why is it higher?','s',['no shared calendar months']),
      ('Compare wind speed across both regions in 2021','n',['2021']),
      ('Explain that contrast','s',['2021','jet']),
      ('Could sampling affect this?','s',['reanalysis']),
      ('Explain rainfall differences in both basins','s',['convection'])])
chat([('Compare oxygen in both seas at 200 m','n',['200 ± 5']),
      ('Why?','s',['microbes','200 ± 5']),
      ('What about the surface?','s',['photosynthesis','surface']),
      ('Explain that simply','s',['Tiny algae'])])
print('OK')

