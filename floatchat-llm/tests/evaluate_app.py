"""Run real FloatChat turns serially, recording model usage without keys."""
import json,time,sys,traceback
from pathlib import Path
from llm_engine import FloatChat
from conversation_engine import Conversation
import qc_policy
D=Path('reports/evaluation')
D.mkdir(exist_ok=True)
def science():
    return [dict(id=i,q=q,kind='science') for i,q in enumerate(Path('tests/fixtures/science_cases.txt').read_text(encoding='utf-8-sig').splitlines(),1)]
def run(cases):
    sys.stdout.reconfigure(encoding='utf8')
    qc_policy.adjusted.set(True)
    bot=FloatChat()
    for case in cases:
        i=case['id']
        f=D/f'{i:03}.json'
        if f.exists() and '--redo' not in sys.argv:continue
        t=time.time()
        n=bot.calls
        try:
            prev=json.loads((D/f"{case['parent']:03}.json").read_text(encoding='utf8'))['context'] if case.get('parent') else None
            bot.conversation=Conversation(prev)
            r=bot.ask(case['q'])
            data=dict(case=case,context=bot.conversation.previous,response=r,calls=bot.calls-n,seconds=time.time()-t)
            f.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False),encoding='utf8')
            print(i,data['calls'],r['answer'][:60],flush=True)
        except Exception as e:
            print(i,type(e).__name__,getattr(e,'code',None),traceback.extract_tb(e.__traceback__)[-1].lineno,flush=True)
            if getattr(e,'code',None) in (403,429):break
    bot.client.close()
if __name__=='__main__':
    cases=science() if 'science' in sys.argv else json.loads(Path('tests/fixtures/cases.json').read_text(encoding='utf8'))
    ids=[int(x) for x in sys.argv if x.isdigit()]
    run([x for x in cases if not ids or x['id'] in ids])
