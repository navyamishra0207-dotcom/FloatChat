"""Exercise actual Streamlit messages, tables, Plotly values and downloads."""
from streamlit.testing.v1 import AppTest
from unittest.mock import patch
import os,json,numpy as np,base64

def yvalues(trace):
    v=trace['y']
    if isinstance(v,dict):return list(np.frombuffer(base64.b64decode(v['bdata']),dtype=v['dtype']))
    return list(v)

with patch.dict(os.environ,GEMINI_API_KEY=''):
    app=AppTest.from_file('../app.py',default_timeout=180).run()
    for q in ['Compare oxygen in both seas at 200 m','Show the graph','What about salinity?',
              'What about during the southwest monsoon?',
              'Why is the Bay of Bengal generally warmer than the Arabian Sea despite receiving more rainfall?',
              'Plot daily SST in Bay of Bengal in 2008']:
        app.chat_input[0].set_value(q).run()
        assert not app.exception and not app.error,q
        r=app.session_state.messages[-1]['response']
        assert not r['calls'] and len(r['result'])==1,(q,r['answer'])
        item=r['result'][0]
        rows=item['outputs'][0]['rows']
        spec=json.loads(app.get('plotly_chart')[-1].proto.spec)
        actual=[v for t in spec['data'] for v in yvalues(t)]
        np.testing.assert_allclose(sorted(actual),sorted(x['mean'] for x in rows),rtol=1e-7)
        if len(rows)==2 and not r.get('graph_only'):assert '| Region |' in r['answer']
        if r.get('sources'):
            assert 'Scientific references' in r['answer'] and '### 1.' in r['answer']
            assert any('[1]' in e.label for e in app.expander)
        assert app.get('download_button')
        print(q,len(rows),'OK',flush=True)

