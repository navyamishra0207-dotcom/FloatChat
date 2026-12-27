"""Replay recorded Gemini selection and planning through the final local citation and response code."""
import json
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from conversation_engine import Conversation
from assistant_engine import answer
from analytics import Plan
import qc_policy
qc_policy.adjusted.set(True)
out=Path('reports/science_replay')
out.mkdir(exist_ok=True)
b=SimpleNamespace(conversation=Conversation(),calls=0)
for i in range(1,11):
    directory='science_cyclone' if i in (2,3) else 'science_polished'
    name=f'{i:02}.json'
    d=json.loads((Path('reports')/directory/name).read_text(encoding='utf8'))
    r=d['response']
    with patch('assistant_engine.plan_question',return_value=Plan(science=r['query']['science'])),patch('research.research_parts',return_value=(r['answer'],r['sources'])):
        response=answer(b,d['question'])
    print(i,response['answer'],flush=True)
    d.update(response=response,context=b.conversation.previous,live_calls=r['calls'])
    (out/name).write_text(json.dumps(d,ensure_ascii=False),encoding='utf8')
