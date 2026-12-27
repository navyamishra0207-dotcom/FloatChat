"""Retest final scope, reference and missing-data fixes using fresh application sessions."""
import os,json
os.environ['GEMINI_API_KEY']=''
from pathlib import Path
from llm_engine import FloatChat
from conversation_engine import Conversation
import qc_policy
qc_policy.adjusted.set(True)
bot=FloatChat()
def chats():
    yield 'demo1',['What is a deep chlorophyll maximum?','Explain that more simply.']
    yield 'missing',['Compare pH in both seas at 271 m','And in November 2022?','Now at 197 m','Plot those results']
    for i,chat in enumerate(json.load(open('tests/fixtures/v10_dev.json'))):
        if chat[0]['category'] in ('science','concept','premise'):yield str(i),[chat[0]['q']]
    yield 'mixed',['Compare salinity in both seas at 33 m and explain how freshwater affects the contrast']
with open('reports/V10_targeted.jsonl','w',encoding='utf8') as f:
    for k,qs in chats():
        bot.conversation=Conversation()
        bot.last_response=None
        bot.responses={}
        for j,q in enumerate(qs):
            r=bot.ask(q)
            assert not r.get('calls')
            print(json.dumps(dict(id=k+'.'+str(j),q=q,reply=r),default=str),file=f,flush=True)
            print(k,j,len(r['sources']),r['answer'][:54],flush=True)
            if k=='demo1':assert r['sources'] and 'chlorophyll' in r['answer'].lower()
            if k=='mixed':assert 'dilut' in r['answer'].lower()
            if k=='missing' and j==3:assert 'no matching observations' in r['answer'].lower()
