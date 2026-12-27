import json,sys
from pathlib import Path
from streamlit.testing.v1 import AppTest
questions=[
'Compare the average temperatures of the Arabian Sea and Bay of Bengal at 25 metres depth.',
'How does this comparison change at 500 metres depth?',
'At what depth is the temperature 15°C in both regions?',
'How strongly are nitrate and dissolved oxygen correlated below 200 metres in the Bay of Bengal in 2025?',
'Why does the Arabian Sea have an oxygen minimum zone, and how do microbial respiration and ocean circulation contribute to it? Provide scientific citations.']
def run():
    folder=Path('reports/guide_test')
    folder.mkdir(exist_ok=True)
    a=AppTest.from_file('../app.py',default_timeout=240).run()
    assert a.selectbox[0].value=='Adjusted Argo'
    count=0
    for i,q in enumerate(questions,1):
        a.chat_input[0].set_value(q).run()
        assert not a.exception and not a.error,(i,[x.value for x in a.error])
        assert len(a.session_state.messages)==i
        r=a.session_state.messages[-1]['response']
        graphs=a.get('plotly_chart')
        specs=[json.loads(g.proto.spec) for g in graphs[count:]]
        count=len(graphs)
        (folder/f'{i}.json').write_text(json.dumps(dict(question=q,response=r,graphs=specs),ensure_ascii=False),encoding='utf8')
        print(i,r['calls'],len(specs),r['query'],r['answer'][:660],flush=True)
if __name__=='__main__':run()
