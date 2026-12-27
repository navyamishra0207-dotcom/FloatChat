"""Only public test questions. Resume after a provider pause without repeating completed turns."""
import sys,json,time
from pathlib import Path
import qc_policy,gemini_pacing
from llm_engine import FloatChat
from conversation_engine import Conversation

chats=[
['Why is the Bay of Bengal generally warmer than the Arabian Sea despite receiving more rainfall?',
 'Explain that in simpler words.'],
['Compare oxygen in both seas at 200 m','Why is there a difference?', 'What about during the southwest monsoon?', 'Show me the graph.'],
['Why can rain create a shallow mixed layer without making the isothermal layer equally shallow? Explain in detail.',
 'How would stronger winds affect that?'],
['How does oxygen solubility change as seawater warms?', 'How does microbial respiration affect it?'],
['Mean rainfall in the Bay of Bengal in 2017 and explain how rainfall affects surface salinity',
 'What about the previous year?'],
['Explain how non-photochemical quenching affects estimates of chlorophyll from floats.'],
['How do monsoon winds and ocean circulation influence oxygen supply in the Arabian Sea?'],
['Explain in detail how sinking organic matter, respiration and ventilation interact in an oxygen minimum zone.'],
['Why do marine heatwave definitions use a seasonal baseline?'],
['Why can the magnitude of the average wind be smaller than the average wind speed?'],
['How can sensor drift bias a salinity trend and how can delayed-mode quality control help?'],
['Explain coastal upwelling and how it can affect phytoplankton production.']]
def run():
    dest=Path('reports/V7_LIVE.jsonl')
    if '--review' in sys.argv:
        dest=Path('reports/V7_RECHECK.jsonl')
    if '--focus' in sys.argv:
        dest=Path('reports/V7_FOCUS.jsonl')
    if '--seasonal' in sys.argv:dest=Path('reports/V7_SEASONAL.jsonl')
    if '--transport' in sys.argv:dest=Path('reports/V7_TRANSPORT.jsonl')
    if '--fresh' in sys.argv and dest.exists():dest.rename(dest.with_suffix('.'+str(time.time_ns())+'.jsonl'))
    rows=[json.loads(x) for x in dest.read_text(encoding='utf8').splitlines()] if dest.exists() else []
    qc_policy.adjusted.set(True)
    b=FloatChat()
    if b.offline:raise SystemExit('No configured Gemini key')
    n=0
    selection=[chats[i] for i in [0,1,2,7,10,11]] if '--review' in sys.argv else chats
    if '--focus' in sys.argv:selection=[chats[i] for i in [6,9,10,0]]
    if '--seasonal' in sys.argv:selection=[chats[6],chats[0]]
    if '--transport' in sys.argv:selection=[chats[6]]
    for i,chat in enumerate(selection):
        b.conversation=Conversation()
        b.last_response=None
        b.responses={}
        for q in chat:
            n+=1
            if n<=len(rows):
                last=rows[n-1]
                assert q==last['q']
                b.conversation.previous=last['context']
                b.last_response=last['response']
                continue
            if gemini_pacing.daily_exhausted():raise SystemExit('Daily pause. Resume the same command later.')
            try:r=b.ask(q)
            except Exception as exc:raise SystemExit(f'Paused at {n} ({type(exc).__name__})') from None
            if b.offline:
                reason=getattr(b,'pause_reason','provider unavailable')
                print('Provider pause',reason,flush=True)
                raise SystemExit(f'Paused at {n}. Resume with the same command.')
            row=dict(chat=i+1,q=q,response=r,context=b.conversation.previous)
            with dest.open('a',encoding='utf8') as f:f.write(json.dumps(row,ensure_ascii=False)+'\n')
            print(n,r['calls'],len(r['sources']),r['answer'][:70],flush=True)
    if b.client:b.client.close()
if __name__=='__main__':run()

