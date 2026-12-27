from interview_ranges import audit
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from pathlib import Path
from types import SimpleNamespace
from conversation_engine import Conversation
import json,qc_policy
from assistant_engine import answer
def check():
    qc_policy.adjusted.set(True)
    responses={}
    for n,question in enumerate(audit.questions,1):
        if n in (7,8):continue
        parent,_,q=question.rpartition('|')
        previous=responses[int(parent)] if parent else {}
        b=SimpleNamespace(conversation=Conversation(previous.get('context')),last_response=previous.get('response'),calls=0)
        r=answer(b,q)
        assert r['calls']==0
        if n in (9,16):assert r['query'].get('message')
        else:assert r['result'] and ('https://' in r['answer'] or n==11)
        if n==11:assert r['graph_only'] and r['result']==responses[10]['response']['result']
        if n==4:assert [c['value'] for c in r['result'][0]['plan']['conditions']]==[300,500]
        if n==5:assert len(r['result'][0]['plan']['conditions'])==2
        if n==12:assert r['result'][0]['plan']['months']==[11]
        if n==14:assert r['result'][0]['plan']['output']=='depth_m'
        print(n,r['answer'][:67],flush=True)
        responses[n]=dict(question=q,response=r,context=b.conversation.previous)
    Path('reports/range_interview.json').write_text(json.dumps(responses,ensure_ascii=False),encoding='utf8')
    a=AppTest.from_file('../app.py',default_timeout=150).run()
    a.session_state.messages=list(responses.values())
    a.run()
    assert not a.exception and not a.error and len(a.chat_message)==36
    print('Rendered',len(a.get('plotly_chart')),'charts')
if __name__=='__main__':check()
