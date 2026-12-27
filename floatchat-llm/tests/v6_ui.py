"""Streamlit rendering check with Gemini calls prohibited."""
from streamlit.testing.v1 import AppTest
from unittest.mock import patch
import json
def main():
    app=AppTest.from_file('../app.py',default_timeout=160).run()
    cases=[
        ('Mean rainfall in the Arabian Sea in 2007','rain',1),
        ('Graph that','rain',1),
        ('Plot daily SST in Bay of Bengal in 2008','oisst',366),
        ('Compare oxygen in Arabian Sea and Bay of Bengal at 200 meteres','doxy',2),
        ('Give me the graph for that','doxy',2),
        ('Mean temperature in Bay of Bengal at 50 m in 2005','temperature',1),
        ('Monthly wind speed in Arabian Sea in 2013','wind',12)]
    with patch('llm_engine.FloatChat.generate',side_effect=AssertionError('Unexpected API call')):
        for q,v,n in cases:
            count=len(app.get('plotly_chart'))
            app.chat_input[0].set_value(q).run()
            assert not app.exception and not app.error,(q,app.exception)
            r=app.session_state.messages[-1]['response']
            assert r['calls']==0 and len(r['result'])==1,(q,r['answer'])
            o,=r['result'][0]['outputs']
            assert o['variable']==v and len(o['rows'])==n,(q,o['variable'],len(o['rows']))
            assert ('noaa.gov' if v in ('rain','oisst','wind') else '10.17882/42182') in r['answer']
            if n>1 or q=='Graph that':
                assert len(app.get('plotly_chart'))>count,q
                traces=json.loads(app.get('plotly_chart')[-1].proto.spec)['data']
                assert traces and all('y' in t for t in traces)
            print(q,'OK',n,flush=True)
if __name__=='__main__':main()

