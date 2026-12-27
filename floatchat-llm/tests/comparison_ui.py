"""Check Streamlit chat, plotted values and safe missing-coverage behavior."""
from pathlib import Path
import os,json,math,base64,numpy as np
os.environ['GEMINI_API_KEY']=''
from streamlit.testing.v1 import AppTest
from analytics import region_name

def values(vec):
    if isinstance(vec,dict):
        return np.frombuffer(base64.b64decode(vec['bdata']),dtype=vec['dtype'])
    return vec

def chat(cases):
    a=AppTest.from_file(str(Path('app.py').resolve()),default_timeout=360).run()
    for q,variables,n in cases:
        prev=len(a.get('plotly_chart'))
        a.chat_input[0].set_value(q).run()
        assert not a.exception and not a.error,(q,a.exception,a.error)
        r=a.session_state.messages[-1]['response']
        print(q,r['calls'],r['answer'][:115],flush=True)
        assert not r['calls']
        outputs=[(o,item['plan']) for item in r['result'] for o in item['outputs']]
        assert [o['variable'] for o,t in outputs]==variables
        plots=a.get('plotly_chart')[prev:]
        assert len(plots)==n,(q,len(plots),n)
        for (o,t),chart in zip(outputs,plots):
            traces=json.loads(chart.proto.spec)['data']
            actual={x:y for tr in traces for x,y in zip(tr['x'],values(tr['y']))}
            expected={region_name(row['region']):row[t['statistic']] for row in o['rows']}
            assert actual.keys()==expected.keys() and all(math.isclose(actual[k],expected[k]) for k in actual)
        if n:assert a.get('download_button')
        if r.get('graph_only'):assert ids==[o['result_id'] for o,t in outputs]
        ids=[o['result_id'] for o,t in outputs]
        if 'shared calendar' in r['answer']:assert 'higher**' not in r['answer']
        if q.startswith('Same comparison'):assert all(t.get('start')=='2021-01-01' and t.get('depth')==75 for o,t in outputs)
        if q.startswith('What about'):assert outputs[0][1]['start']=='2021-01-01'
        if q=='Now at 500 m':assert not outputs and 'level' in r['answer']

chat([('Compare temperature and salinity across both regions in 2021',['temperature','salinity'],2),
      ('Same comparison at 75 metres',['temperature','salinity'],2),
      ('Plot both side by side',['temperature','salinity'],2),
      ('What about dissolved oxygen instead?',['doxy'],1),
      ('Now at 500 dbar',['doxy'],1)])
chat([('Arabian Sea pH versus Bay of Bengal pH',['ph'],1),
      ('Use the median instead',['ph'],1),
      ('Show the graph',['ph'],1),
      ('Now restrict it to 2022',['ph'],0),
      ('Show the graph',['ph'],0),
      ('Compare chlorophyll in both seas in 2022',['chlorophyll'],0),
      ('Graph it',['chlorophyll'],0)])
chat([('Contrast wind speed in both seas in 2021',['wind'],1),
      ('What about rainfall?',['rain'],1),
      ('Now at 500 m',[],0),
      ('Bay of Bengal vs Arabian Sea: mixed layer depth',['mld'],1),
      ('Show me a bar chart',['mld'],1)])
print('OK')

