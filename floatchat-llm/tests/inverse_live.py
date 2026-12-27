"""Live Streamlit test, including the user's spelling and the QC transition."""
from streamlit.testing.v1 import AppTest
from pathlib import Path
import json
a=AppTest.from_file('../app.py',default_timeout=180).run()
if a.selectbox:a.selectbox[0].select('Original snapshot').run()
assert a.toggle[0].value
a.chat_input[0].set_value('at what dpeth is temperature 15 degree').run()
assert not a.exception
e=a.session_state.messages[-1]
response=e['response']
print(response['query'],ascii(response['answer']),e.get('chart_error'),flush=True)
assert response['screening']=='Argo QC 1'
assert len(a.get('plotly_chart'))==1 and not a.json
assert response['result']['count']==13304
Path('reports/temperature_15C.json').write_text(json.dumps(response,indent=2,ensure_ascii=False,default=str),encoding='utf8')
Path('reports/temperature_15C.md').write_text(response['answer']+'\n\nScreening · Official Argo raw QC 1. Partial coverage in 2025.',encoding='utf8')
a.toggle[0].set_value(False).run()
assert not a.exception and not a.get('plotly_chart') and a.session_state.messages[-1]['stale']
assert a.session_state.previous_plan is None and 'response' not in a.session_state.messages[-1]
print('Stale result hidden and context invalidated')
