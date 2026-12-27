import json
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from assistant_engine import regional_plan,graph_followup
from analytics import Plan,Task
def check():
    a=AppTest.from_file('../app.py',default_timeout=100).run()
    with patch('llm_engine.FloatChat.generate',side_effect=AssertionError('Unexpected Gemini call')):
        for n,q in enumerate(['Compare the temperatures of bay of bengal and arabian sea at 25 meteres depth','give me the graph for that'],1):
            a.chat_input[0].set_value(q).run()
            assert not a.exception and not a.error
            r=a.session_state.messages[-1]['response']
            print(n,r['answer'],flush=True)
            assert r['calls']==0 and len(r['result'])==1
            rows=r['result'][0]['outputs'][0]['rows']
            assert {x['region']:round(x['mean'],3) for x in rows}=={'ARABIAN_SEA':27.096,'BAY_OF_BENGAL':28.919}
            assert len(a.get('plotly_chart'))==n
            fig=json.loads(a.get('plotly_chart')[-1].proto.spec)
            assert len(fig['data'])==2 and all(trace['type']=='bar' for trace in fig['data'])
            assert len([x for x in a.expander if 'data and methods' in x.label])==1
    assert not graph_followup('Plot that at 75 metres')
    s=Task(variables=['temperature'],depth=25,group_by=['region'])
    b=Task(variables=['temperature'],depth=25,regions=['Bay of Bengal'])
    assert len(regional_plan(Plan(tasks=[s,b])).tasks)==1
    b.depth=100
    assert len(regional_plan(Plan(tasks=[s,b])).tasks)==2
    print('Graph regression passed')
if __name__=='__main__':check()
