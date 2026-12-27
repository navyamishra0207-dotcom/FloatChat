from streamlit.testing.v1 import AppTest
from pathlib import Path
import json
a=AppTest.from_file('../app.py',default_timeout=120).run()
for start in range(1,51,10):
    items=[json.loads(Path(f'reports/audit50/{n:02}.json').read_text(encoding='utf8')) for n in range(start,start+10)]
    a.session_state.messages=[dict(question=d['q'],response=d['response']) for d in items]
    a.run()
    assert not a.exception and not a.error and len(a.chat_message)==20,(start,len(a.chat_message),[x.value for x in a.error],[x.message for x in a.exception])
    print(start+9,len(a.get("plotly_chart")),len(a.get("arrow_vega_lite_chart")),flush=True)
