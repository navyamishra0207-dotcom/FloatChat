"""Offline regression with saved Gemini outputs. Local parsing and calculations run again."""
import json,sys
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from conversation_engine import Conversation
from check200 import check,D
from assistant_engine import answer
from analytics import Plan
import qc_policy
qc_policy.adjusted.set(True)
def replay():
    failed=[]
    for n in (list(map(int,sys.argv[1:])) or range(1,201)):
        obj=json.loads((D/f'{n:03}.json').read_text(encoding='utf8'))
        c=obj['case']; resp=obj['response']; q=resp['query']
        context=json.loads((D/f"{c['parent']:03}.json").read_text(encoding='utf8'))['context'] if c.get('parent') else None
        bot=SimpleNamespace(calls=0,conversation=Conversation(context))
        try:
            if n<=25:
                with patch('assistant_engine.plan_question',return_value=Plan(science=q['science'])),patch('research.research',return_value=(resp['answer'],resp['sources'])):
                    obj['response']=answer(bot,c['q'])
            elif obj['calls']:
                with patch('assistant_engine.plan_question',return_value=Plan.model_validate({k:v for k,v in q.items() if k!='action'})):
                    obj['response']=answer(bot,c['q'])
            else:obj['response']=answer(bot,c['q'])
            check(n,obj)
            (D/f'final_{n:03}.json').write_text(json.dumps(obj['response'],ensure_ascii=False,allow_nan=False),encoding='utf8')
        except Exception as exc:
            print(n,type(exc).__name__,str(exc)[:140],flush=True)
            failed.append(n)
        if n%25==0:print('Checked',n,flush=True)
    print('Failures',failed)
    if failed:sys.exit(1)
if __name__=='__main__':replay()
