"""Run offline sets or selected Gemini conversations. Checkpoint only completed turns."""
import sys,os,json,hashlib,time,traceback
from pathlib import Path
LIVE='--live' in sys.argv
if not LIVE:os.environ['GEMINI_API_KEY']=''
from llm_engine import FloatChat
from conversation_engine import Conversation
import gemini_pacing,qc_policy
def main():
    group,label=sys.argv[1:3]
    f=Path('tests/fixtures/v10_'+group+'.json')
    assert hashlib.sha256(f.read_bytes()).hexdigest()=={'dev':'32ce20901f69f4480bbef0afba5cd0f0ffcc8fa635d0f4c4968fb5c8dc0bde0b','holdout':'7c084042bf1eafa9d4987c4f6b9b6920dffd9e3a6bc1212cf3560dd4baa27a6e'}[group]
    qc_policy.adjusted.set(True)
    b=FloatChat()
    if not LIVE:b.offline=True
    elif b.offline:raise SystemExit('No Gemini connection')
    rev=hashlib.sha256(repr((qc_policy.revision(),b.model,LIVE,f.read_bytes())).encode()).hexdigest()
    path=Path(f'reports/V10_{label}_{group}.jsonl')
    done={r['id']:r for r in map(json.loads,path.read_text(encoding='utf8').splitlines())} if path.exists() else {}
    for i,chat in enumerate(json.loads(f.read_text())):
        if '--science' in sys.argv and chat[0]['category'] not in ('concept','science','mixed','premise'):continue
        if '--sample' in sys.argv and i not in [0,30,31,32,34,36,40,45,49,60,62,80,82,130,150]:continue
        if LIVE and '--all' not in sys.argv and i not in [30,31,34,36,45,62,80,82,150]:continue
        b.conversation=Conversation()
        b.last_response=None
        b.responses={}
        for j,row in enumerate(chat):
            k=f'{i}.{j}'
            if k in done:
                assert done[k]['revision']==rev,'Revision changed. Use a fresh label.'
                b.conversation.previous=done[k]['context']
                b.last_response=done[k]['reply']
                continue
            if LIVE and gemini_pacing.daily_exhausted():raise SystemExit('Daily pause before '+k)
            try:
                r=b.ask(row['q'])
                if LIVE and (b.offline or 'Gemini is unavailable' in r['answer']):raise SystemExit('Paused before '+k)
                if not LIVE:assert not r.get('calls')
            except Exception as e:
                if LIVE:raise SystemExit('Paused '+k+' '+type(e).__name__) from None
                traceback.print_exc()
                r=dict(answer='',error=type(e).__name__,result=[],sources=[])
            if not LIVE:
                from copy import deepcopy
                r=deepcopy(r)
                for item in r['result']:
                    for o in item['outputs']:
                        for field in ('pairs','points','histogram','qc_audit','sensitivity'):o.pop(field,None)
            result=dict(id=k,revision=rev,**row,reply=r,context=b.conversation.previous)
            with path.open('a',encoding='utf8') as out:print(json.dumps(result,default=str),file=out)
            print(k,r.get('calls'),len(r['sources']),r['answer'][:45],flush=True)
    if b.client:b.client.close()
if __name__=='__main__':main()
