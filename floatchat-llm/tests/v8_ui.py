"""Exercise adjusted-mode display, scope, download identity and sampling chart controls."""
import os,json
os.environ['GEMINI_API_KEY']=''
from streamlit.testing.v1 import AppTest
from pathlib import Path
a=AppTest.from_file(str(Path('app.py').resolve()),default_timeout=240).run()
last=None
for q in ['Compare oxygen in both seas at 300 m','Use equal weight per profile','Plot this','Compare pH in both seas at 200 m','Compare nitrate in both seas at 100 m in 2026','Estimate the shallowest 18 degree isotherm in Arabian Sea in 2020']:
    a.chat_input[0].set_value(q).run()
    assert not a.exception and not a.error,q
    r=a.session_state.messages[-1]['response']
    assert not r['calls'] and r['result'],(q,r['answer'])
    o=r['result'][0]['outputs'][0]
    assert len(o['result_id'])==16
    if q=='Plot this':
        assert last==o['result_id'] and r['graph_only']
    last=o['result_id']
    if 'oxygen' in q or 'profile' in q or q=='Plot this':
        spec=json.loads(a.get('plotly_chart')[-1].proto.spec)
        import numpy as np,base64
        def values(t):
            y=t['y']
            return list(np.frombuffer(base64.b64decode(y['bdata']),dtype=y['dtype'])) if isinstance(y,dict) else y
        assert np.allclose(sorted(v for t in spec['data'] for v in values(t)),sorted(x['mean'] for x in o['rows']))
    if 'pH' in q:assert 'No shared calendar months' in r['answer']
    assert a.get('download_button')
    print(q,last,'OK',flush=True)
