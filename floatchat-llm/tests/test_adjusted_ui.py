"""Run common adjusted interactions in Streamlit with real data, offline."""
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from analytics import Plan,Task
from assistant_engine import describe

def check():
    a=AppTest.from_file('../app.py',default_timeout=160).run()
    assert not a.exception and a.selectbox[0].value=='Adjusted Argo'
    tasks=[
        Task(kind='inverse',variables=['temperature'],target=15),
        Task(variables=['temperature'],group_by=['year','region'],pressure=100),
        Task(kind='correlation',variables=['doxy','nitrate'],regions=['Arabian Sea']),
        Task(kind='map',variables=['temperature'],start='2021-01-01',end='2021-01-31'),
        Task(kind='extreme',variables=['salinity'],statistic='maximum',start='2022-01-01',end='2022-01-31'),
        Task(kind='coverage',variables=['ph'],end='2019-12-31')]
    with patch('assistant_engine.plan_question',return_value=Plan(tasks=tasks)):
        a.chat_input[0].set_value('Check all views').run()
    assert not a.exception and not a.error
    r=a.session_state.messages[-1]['response']
    assert len(a.get('plotly_chart'))==3 and len(r['result'])==6
    out=[t['outputs'][0] for t in r['result']]
    assert out[0]['rows'][0]['count']==76466
    assert sum(x['count'] for x in out[1]['rows'])==105116
    assert out[2]['rows'][0]['count']==13184
    assert 'No matching pH' in r['answer']
    p=out[4]['points'][0]
    profile=Task(kind='profile',variables=['salinity'],platform=p['platform'],cycle=p['cycle'])
    with patch('assistant_engine.plan_question',return_value=Plan(tasks=[profile])):
        a.chat_input[0].set_value('Show the profile').run()
    assert not a.exception and not a.error and len(a.get('plotly_chart'))==4
    a.toggle[0].set_value(False).run()
    assert a.session_state.previous_plan is None and all(m['stale'] for m in a.session_state.messages)
    print('Adjusted chart, map, summary, missing data, correlation, profile and toggle tests passed')
if __name__=='__main__':check()
