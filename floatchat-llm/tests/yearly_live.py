"""Exercise the exact yearly query, including Gemini, via the app."""
from streamlit.testing.v1 import AppTest
import json
from pathlib import Path
a=AppTest.from_file('../app.py',default_timeout=150).run()
if a.selectbox:a.selectbox[0].select('Original snapshot').run()
assert a.toggle[0].value
a.chat_input[0].set_value('what is the yearly temperature at dbar 100').run()
assert not a.exception
e=a.session_state.messages[-1]
r=e['response']
print(r['query'],ascii(r['answer']),len(a.get('plotly_chart')))
assert r['screening']=='Argo QC 1' and len(a.get('plotly_chart'))==1
assert len(r['result']['rows'])==14 and '| Year |' in r['answer']
Path('reports/yearly_100dbar.json').write_text(json.dumps(r,indent=2,ensure_ascii=False),encoding='utf8')
