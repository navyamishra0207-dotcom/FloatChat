from streamlit.testing.v1 import AppTest
import json
from pathlib import Path
app=AppTest.from_file('../app.py',default_timeout=150).run()
for i,q in enumerate(['Compare the average temperature and salinity of the Arabian Sea and Bay of Bengal between 100 and 200 metres in 2022, and explain the scientific reasons behind their differences.', 'Show the monthly temperature trends in the Bay of Bengal at 100 dbar in 2023 and explain how monsoon activity influences these variations using scientific research.'],1):
    app.chat_input[0].set_value(q).run()
    entry=app.session_state.messages[-1]
    print(i,len(app.exception),len(app.get('plotly_chart')),entry.get('error',''),entry.get('chart_error',''),flush=True)
    if 'response' in entry:
        Path(f'reports/answer_check_{i}.json').write_text(json.dumps(entry['response'],indent=2,ensure_ascii=False,default=str),encoding='utf8')
