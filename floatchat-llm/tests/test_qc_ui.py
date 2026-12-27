"""Test the Streamlit QC toggle and both chart paths without making API calls."""
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from llm_engine import Query
import qc_policy
assert qc_policy.available()
with patch('llm_engine.FloatChat.parse',return_value=Query(action='time_series',variable='temperature',pressure=100.,frequency='yearly')):
    a=AppTest.from_file('../app.py',default_timeout=90).run()
    if a.selectbox:a.selectbox[0].select('Original snapshot').run()
    for strict,count in [(True,26011),(False,29664),(True,26011)]:
        a.toggle[0].set_value(strict).run()
        a.chat_input[0].set_value('what is the yearly temperature at dbar 100').run()
        assert not a.exception
        e=a.session_state.messages[-1]
        r=e['response']
        assert sum(x['count'] for x in r['result']['rows'])==count
        assert 'figure' in e and '| Year |' in r['answer']
        print(r['screening'],count)
