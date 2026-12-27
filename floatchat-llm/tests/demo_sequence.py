"""Live five-turn presentation check. The science question uses Gemini."""
from streamlit.testing.v1 import AppTest
import json
from pathlib import Path
questions=[
'Compare the mean salinity at 75 dbar in both seas during 2024.',
'Repeat at 275 dbar.',
'At what depths was salinity between 34 and 35 PSU in the Bay of Bengal in 2024?',
'Compare both seas.',
'How does freshwater from rivers affect vertical mixing in the Bay of Bengal? Provide scientific citations.']
if __name__=='__main__':
    a=AppTest.from_file('../app.py',default_timeout=240).run()
    answers=[]
    for i,q in enumerate(questions,1):
        a.chat_input[0].set_value(q).run()
        assert not a.error and not a.exception,(i,[e.value for e in a.error])
        r=a.session_state.messages[-1]['response']
        charts=a.get('plotly_chart')
        print(i,len(charts),r['calls'],r['answer'],flush=True)
        answers.append(dict(q=q,r=r,charts=len(charts),fig=json.loads(charts[-1].proto.spec) if len(charts)==i else None))
        Path('reports/demo_sequence.json').write_text(json.dumps(answers,ensure_ascii=False),encoding='utf8')
