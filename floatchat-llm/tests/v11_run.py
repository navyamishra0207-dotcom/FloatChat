"""Checkpointed V11 benchmark. Never log credentials or exception bodies."""
from pathlib import Path
import hashlib,json,os,sys,time,re
live='--live' in sys.argv
if not live:os.environ['GEMINI_API_KEY']=''
from llm_engine import FloatChat
from conversation_engine import Conversation
import qc_policy,gemini_pacing
def main():
    group,label=sys.argv[1:3]
    assert re.fullmatch('[a-z0-9_]+',label)
    f=Path(f'tests/fixtures/v11_{group}.json')
    assert hashlib.sha256(f.read_bytes()).hexdigest()=={'dev':'c767d4da2bb95da9461626c4458db2315b54d2d478cd5fa506e16ceec3560f8e','holdout':'028e9421e453edbb9b3ba5f1a8e19f259f44d333ee492be468e3e9ead111ff7c'}[group]
    qc_policy.adjusted.set(True)
    bot=FloatChat()
    if live and bot.offline:raise SystemExit('Gemini not configured')
    rev=hashlib.sha256(repr((qc_policy.revision(),bot.model,live,f.read_bytes(),[p.read_bytes() for p in sorted(Path('src').glob('*.py'))])).encode()).hexdigest()
    path=Path('reports')/f'V11_{label}_{group}.jsonl'
    done={r['id']:r for r in map(json.loads,path.read_text(encoding='utf8').splitlines())} if path.exists() else {}
    assert all(x['revision']==rev for x in done.values()),'Use a new label'
    chats=list(enumerate(json.loads(f.read_text())))
    if '--sample' in sys.argv:
        chats=[(i,c) for i,c in chats if len(c)>2 and i in (355,357,361) or i in (356,362,363) or len(c)==1 and i%6==0 or i in (36,43,47,58,78,94,95,99,145,146,147,148,260,348)]
    if live:
        order={'science':0,'mixed':1,'concept':2,'premise':3,'comparison':4}
        chats=sorted([(i,c) for i,c in chats if c[0]['category'] in order],key=lambda t:(t[0]%10,order[t[1][0]['category']]))
        chats=[(i,c) for i,c in chats if len(c)==1 or i in (355,356,357)]
    if '--confirm' in sys.argv:
        assert group=='dev'
        chats=[(i,c) for i,c in chats if i in {0,40,43,49,50,73,306,314,323,325,145}]
    if '--continue-live' in sys.argv:
        assert live and group=='dev'
        prior={a['id'] for a in map(json.loads,Path('reports/V11_live_dev.jsonl').read_text(encoding='utf8').splitlines())}
        chats=[(i,c) for i,c in chats if not all(f'{i}.{j}' in prior for j in range(len(c)))]
        chats.sort(key=lambda pair:(len(pair[1])==1,pair[0]!=84))
    if '--targeted' in sys.argv:
        chats=[(i,c) for i,c in chats if c[0]['category'] in {'challenge','science','premise','concept','ambiguous','unsupported'} or i in {145,153,355,356}]
    for i,c in chats:
        bot.conversation=Conversation()
        bot.responses={}
        bot.last_response=None
        bot.timeline=[]
        for j,row in enumerate(c):
            k=f'{i}.{j}'
            if k in done:
                bot.conversation.previous=done[k]['context']
                bot.last_response=done[k]['reply']
                bot.timeline=done[k].get('timeline',[])
                continue
            if live and gemini_pacing.daily_exhausted():raise SystemExit('Daily pause before '+k)
            t=time.perf_counter()
            try:
                r=bot.ask(row['q'])
                if live and (bot.offline or 'Gemini is unavailable' in r['answer']):
                    reason=getattr(bot,'pause_reason','unavailable')
                    print('Provider paused',reason,'calls',r.get('calls'),flush=True)
                    raise SystemExit('Provider pause before '+k)
                if not live:assert not r.get('calls')
            except Exception as exc:
                if live:raise SystemExit('Paused at '+k+' '+type(exc).__name__) from None
                r=dict(error=type(exc).__name__,answer='',result=[],sources=[])
            output=dict(id=k,revision=rev,live=live,seconds=time.perf_counter()-t,**row,reply=r,context=bot.conversation.previous,timeline=bot.timeline)
            with path.open('a',encoding='utf8') as fh:print(json.dumps(output,default=str),file=fh)
            print(k,r.get('calls'),len(r['sources']),r.get('error',r['answer'][:55]),flush=True)
    if bot.client:bot.client.close()
if __name__=='__main__':main()
