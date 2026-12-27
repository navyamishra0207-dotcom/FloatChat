"""Small live Gemini-only regression suite. Resume by rerunning after quota reset."""
import json,hashlib,os,time
from pathlib import Path
import qc_policy,gemini_pacing
from llm_engine import FloatChat
from conversation_engine import Conversation
chats=[
['Why does conductivity alone fail to determine ocean salinity at depth?', 'Where does pressure enter that calculation?'],
['How can a sensor return negative nitrate in near-surface seawater even after quality control?', 'Would replacing those values with zero change the mean?'],
['How might monsoon winds and river runoff have opposing effects on mixing in the Bay of Bengal?', 'Does a shallow mixed layer alone prove that a barrier layer formed?'],
['Why can oxygen and temperature correlations reverse when we analyze separate depths?', 'Could this prove that warming caused oxygen loss?'],
['Compare dissolved oxygen in both seas at 245 m and explain how ventilation could affect the contrast.', 'Give me the graph for that'],
]
chats += [
['Why can the Bay of Bengal stay warmer than the Arabian Sea despite heavier rainfall? Explain the mechanisms and use observations where appropriate.', 'Explain that more simply.'],
['Compare temperature in both seas at 25 m and explain how monsoon mixing and upwelling could contribute to differences.', 'Show the graph and explain it.'],
]
chats=chats[-2:]
def main():
    qc_policy.adjusted.set(True)
    b=FloatChat()
    if b.offline:raise SystemExit('Gemini unavailable')
    digest=hashlib.sha256(repr((chats,b.model,qc_policy.revision())).encode()).hexdigest()
    dest=Path('reports/V10_compare_'+digest[:12]+'.jsonl')
    print(dest,flush=True)
    done={r['key']:r for r in map(json.loads,dest.read_text(encoding='utf8').splitlines())} if dest.exists() else {}
    for i,chat in enumerate(chats):
        b.conversation=Conversation()
        b.last_response=None
        b.responses={}
        for j,q in enumerate(chat):
            k=f'{i}.{j}'
            if k in done:
                b.conversation.previous=done[k]['context']
                b.last_response=done[k]['response']
                continue
            if gemini_pacing.daily_exhausted():raise SystemExit('Daily pause before '+k)
            try:r=b.ask(q)
            except Exception as e:raise SystemExit('Stopped before '+k+' '+type(e).__name__) from None
            if b.offline or 'Gemini is unavailable' in r['answer']:raise SystemExit('Paused before '+k+' '+str(getattr(b,'pause_reason','unavailable')))
            with dest.open('a',encoding='utf8') as f:
                print(json.dumps(dict(key=k,digest=digest,question=q,context=b.conversation.previous,response=r),default=str),file=f)
            print(k,r['calls'],len(r['sources']),r['answer'][:70],flush=True)
    if b.client:b.client.close()
if __name__=='__main__':main()
