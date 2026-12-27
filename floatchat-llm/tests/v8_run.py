"""Checkpoint whole conversations, including zero-call turns. Never save credentials."""
from pathlib import Path
import sys, os, json, time, hashlib
LIVE = '--live' in sys.argv
if not LIVE:
    os.environ['GEMINI_API_KEY']=''
from llm_engine import FloatChat
from conversation_engine import Conversation
import qc_policy, gemini_pacing

def main():
    qs=Path('tests/v8_benchmark.txt')
    chats=qs.read_text(encoding='utf-8-sig').splitlines()
    assert len(chats)==40 and all(len(c.split('|'))==3 for c in chats)
    qc_policy.adjusted.set(True)
    qc_policy.local_checks.set(True)
    bot=FloatChat()
    if not LIVE:bot.offline=True
    elif bot.offline:raise SystemExit('No Gemini connection')
    dest=Path('reports/V8_'+sys.argv[1]+'.jsonl')
    prev=[json.loads(l) for l in dest.read_text(encoding='utf8').splitlines()] if dest.exists() else []
    digest=hashlib.sha256(qs.read_bytes()).hexdigest()
    for i,chat in enumerate(chats,1):
        if '--focus' in sys.argv and i not in (12,15,16,17):continue
        if '--mixed' in sys.argv and not 21<=i<=30:continue
        if '--theory' in sys.argv and not 11<=i<=20:continue
        if '--science' in sys.argv and not 11<=i<=30:continue
        bot.conversation=Conversation()
        bot.last_response=None
        bot.responses={}
        for j,q in enumerate(chat.split('|'),1):
            key=f'{i}.{j}'
            row=next((r for r in prev if r['id']==key),None)
            if row:
                assert row['q']==q and row['digest']==digest
                bot.conversation.previous=row['context']
                bot.last_response=row['response']
                continue
            if LIVE and gemini_pacing.daily_exhausted():raise SystemExit('Daily pause before '+key)
            t=time.perf_counter()
            try:r=bot.ask(q)
            except Exception as exc:
                if LIVE:raise SystemExit('Paused '+key+' '+type(exc).__name__) from None
                r=dict(answer='Exception '+type(exc).__name__,result=[],sources=[])
            if LIVE and bot.offline:raise SystemExit('Paused before '+key+' '+getattr(bot,'pause_reason','provider unavailable'))
            if not LIVE:assert not r.get('calls')
            row=dict(id=key,digest=digest,q=q,seconds=round(time.perf_counter()-t,3),context=bot.conversation.previous,response=r)
            with dest.open('a',encoding='utf8') as f:f.write(json.dumps(row,ensure_ascii=False,default=str)+'\n')
            print(key,r.get('calls'),r['answer'][:46],flush=True)
    if bot.client:bot.client.close()
if __name__=='__main__':main()
