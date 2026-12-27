from streamlit.testing.v1 import AppTest
from pathlib import Path
import json
def compare(a,b):
    if isinstance(a,dict):
        assert a.keys()==b.keys(),(a.keys(),b.keys())
        for key in a:compare(a[key],b[key])
    elif isinstance(a,(list,tuple)):
        assert len(a)==len(b)
        for x,y in zip(a,b):compare(x,y)
    elif isinstance(a,float):
        import math
        assert math.isclose(a,b,rel_tol=1e-8,abs_tol=1e-8),(a,b)
    else:assert a==b,(a,b)
a=AppTest.from_file('../app.py',default_timeout=140).run()
for n in [1,2,3,4,5,8,9,10,11,13,14,15,17,18,19]:
    obj=json.loads(Path(f'reports/final_review/{n:02}.json').read_text(encoding='utf8'))
    a.chat_input[0].set_value(obj['q']).run()
    assert not a.exception and not a.error,(n,[e.value for e in a.error])
    entry=a.session_state.messages[-1]
    assert 'response' in entry,(n,entry.get('error'))
    r=entry['response']
    print(n,r['answer'][:70],flush=True)
    assert r['calls']==0,n
    if n in [1,2,3,4,5,8,10,13,14]:compare(r['result'],obj['response']['result'])
assert len(a.get('plotly_chart'))>=5
print('Conversation passed')
