"""Offline regression for repeated variables, chart reuse and weighting sensitivity."""
from pathlib import Path
import os
os.environ['GEMINI_API_KEY']=''
from streamlit.testing.v1 import AppTest
from dialogue_v11 import regional_pair
for q,key,value in [('salinity in bay of bengal versus salinity in arabian sea at 200 m','depth',200),
                    ('arabian sea temperature vs bay of bengal temperature at 500 dbar','pressure',500)]:
    assert getattr(regional_pair(q,10).tasks[0],key)==value
for q in ['arabian sea oxygen vs bay of bengal nitrate','arabian sea oxygen at 10 m vs bay of bengal oxygen at 20 m']:
    plan=regional_pair(q,10)
    assert plan is None or (plan.message and not plan.tasks)
a=AppTest.from_file(str(Path('app.py').resolve()),default_timeout=180).run()
for box in a.checkbox:
    if box.label=='Keep answers brief':box.uncheck().run()
for i,q in enumerate(['arabian sea dissolved oxygen vs bay of bengal dissolved oxygen','Show the graph','Use area weighted grid','Repeat at 200 m']):
    a.chat_input[0].set_value(q).run()
    assert not a.exception and not a.error
    r=a.session_state.messages[-1]['response']
    print(i,r['calls'],r['answer'][:185],flush=True)
    assert not r['calls'] and r['result']
    item=r['result'][0]
    o=item['outputs'][0]
    assert o['variable']=='doxy' and len(o['rows'])==2
    if i==0:
        first=o['result_id']
        assert all(x in r['answer'] for x in ['8.134','Bay of Bengal','40.278','48.412','55.085','52.970','818','all sampled depths','Argo GDAC'])
        assert 'each reading' in r['answer'].splitlines()[0]
    if i==1:assert o['result_id']==first
    if i==2:assert item['plan']['weighting']=='grid' and 'Arabian Sea' in r['answer'].splitlines()[0]
    if i==3:assert item['plan']['depth']==200 and 'all sampled depths' not in r['answer']
    assert a.get('plotly_chart') and a.get('download_button')
print('OK')

