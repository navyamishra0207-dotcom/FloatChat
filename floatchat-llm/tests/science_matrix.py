"""Exercise the adjusted chat path with the provider disabled."""
import os,sys,json,re
os.environ['GEMINI_API_KEY']=''
from pathlib import Path
from llm_engine import FloatChat
from analytics import NAMES
import qc_policy
qc_policy.adjusted.set(True)

def prompts(n):
    return [f"Why does {n} differ between the Arabian Sea and the Bay of Bengal?",
            f"What explains the difference in {n} across both basins?",
            f"BoB vs Arabian Sea: what drives the contrast in {n}?",
            f"How come the two seas have different {n} values?",
            f"Explain the regional differences in {n} between Arabian Sea and Bay of Bengal with citations."]

def run(label):
    bot=FloatChat()
    assert bot.offline
    with Path('reports/logs/'+label+'.jsonl').open('w',encoding='utf8') as out:
        for v,n in NAMES.items():
            for i,q in enumerate(prompts(n)[:1 if label.endswith('before') else 5]):
                bot.conversation.previous=None
                bot.last_response=None
                for user in ([q] if i or label.endswith('before') else [q,"Could sampling affect that contrast?","Explain it in simpler terms.","What about the monsoon?"]):
                    try:
                        r=bot.ask(user)
                        row=dict(field=v,q=user,answer=r['answer'],calls=r['calls'],refs=r['sources'],result=bool(r['result']),topic=r['query'].get('science'))
                    except Exception as exc:
                        row=dict(field=v,q=user,error=type(exc).__name__)
                    print(json.dumps(row,default=str),file=out,flush=True)
            print(v,flush=True)
if __name__=='__main__':run(sys.argv[1])

