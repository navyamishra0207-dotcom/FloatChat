"""Check full UI rendering, data identity and cautions across multi-turn paths."""
from pathlib import Path
import os
os.environ['GEMINI_API_KEY']=''
from streamlit.testing.v1 import AppTest
a=AppTest.from_file(str(Path('app.py').resolve()),default_timeout=240).run()
qs=['Compare pH in both seas at 200 m','Show the graph','Show the graph and explain it',
    'Compare temperature in both seas at 100 m','Show the graph','Show the graph and explain it',
    'Compare nitrate in both seas at 10 m','Use area weighted grid','Compare oxygen in both seas at 200 m in 2026',
    'What about salinity?','Compare oxygen in both seas at 220 m by month','Correlation between temperature and dissolved oxygen in the Arabian Sea',
    'What is the mean depth of the 19 degree isotherm in the Bay of Bengal in July 2021?']
for i,q in enumerate(qs):
    a.chat_input[0].set_value(q).run()
    assert not a.exception and not a.error,(q,a.exception,a.error)
    r=a.session_state.messages[-1]['response']
    assert r['result'] and not r['calls'],(q,r['answer'])
    o=r['result'][0]['outputs'][0]
    if i<3:assert 'No shared calendar months' in r['answer'] and 'higher' not in r['answer']
    if i in [3,4,5]:assert 'ranking depends' in r['answer']
    if i in [1,2,4,5]:assert last==o['result_id']
    if i==6:assert 'Retained 271' in r['answer']
    if i==7:assert r['result'][0]['plan']['weighting']=='grid'
    if i==9:assert '2026' in r['answer'] and o['variable']=='salinity'
    if i==10:assert 'month' in r['result'][0]['plan']['group_by']
    if i==11:assert len(o['conditioned'])>2
    if i==12:assert '138.51' in r['answer']
    last=o['result_id']
    assert a.get('plotly_chart') and a.get('download_button')
    print(i,last,q,'OK',flush=True)
