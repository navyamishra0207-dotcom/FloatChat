"""Exercise ten additional concept and ten observation conversations offline."""
from pathlib import Path
import os,json
os.environ['GEMINI_API_KEY']=''
import qc_policy
from llm_engine import FloatChat
from conversation_engine import Conversation
qc_policy.adjusted.set(True)
b=FloatChat()
qs=[
('What is a Wyrtki jet?','Summarize that in one sentence.'),
('What is a deep chlorophyll maximum?','Explain that more simply.'),
('What is the biological carbon pump?','Give the short version.'),
('What is a CTD sensor?','What is a conductivity cell?'),
('What is a halocline?','What is a pycnocline?'),
('What is an oceanic Rossby wave?','What is the Somali Current?'),
('What is a temperature inversion?','Give the short version.'),
('What is seawater alkalinity?','What is ocean acidification?'),
('What is ocean ventilation?','Explain that briefly.'),
('What is an Argo profiling cycle?','Do all floats measure pH?'),
('Compare temperature in both seas at 40 m','Use equal weight per profile'),
('Compare dissolved oxygen in both seas at 200 m','Use equal weight per float'),
('What is the mean depth of the 19 degree isotherm in the Bay of Bengal in July 2021?','And in October?'),
('Compare nitrate in both seas at 10 m','Show the graph'),
('Compare salinity in both seas at 100 m','Use area weighted grid'),
('Correlation between temperature and dissolved oxygen in the Arabian Sea','What about at 200 m?'),
('Compare pH in both seas at 200 m','Show the graph and explain it'),
('Compare oxygen in both seas at 200 m in 2026','What about salinity?'),
('Mean temperature in the Arabian Sea at 125 m in July 2021','Now in 2022'),
('Compare chlorophyll in both seas at 100 m','How many floats contributed?')]
with Path('reports/V10_demo.jsonl').open('w',encoding='utf8') as f:
    for i,chat in enumerate(qs):
        b.conversation=Conversation()
        b.last_response=None
        b.responses={}
        for j,q in enumerate(chat):
            r=b.ask(q)
            print(json.dumps(dict(id=i,turn=j,q=q,answer=r['answer'],calls=r.get('calls'),sources=len(r['sources']),results=len(r['result']))),file=f,flush=True)
            print(i,j,len(r['result']),len(r['sources']),r['answer'][:61],flush=True)
