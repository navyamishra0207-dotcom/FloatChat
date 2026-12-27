"""Paired source evaluation. Named references are positives, not the only useful papers."""
import json,time
from pathlib import Path
from v8_retrieval import queries
from rag import retrieve
from evidence_v10 import enrich
from evidence_plan import plan_evidence
additional=[
('What are the inputs to Practical Salinity from conductivity using gsw_SP_from_C?','gsw_SP_from_C'),
('What geographical information does the Absolute Salinity conversion use?','gsw_SA_from_SP'),
('What is the reference pressure of sigma0 potential density anomaly?','gsw_sigma0'),
('What does the TEOS oxygen solubility function calculate?','gsw_O2sol'),
('What is the buoyancy frequency squared for a seawater profile?','gsw_Nsquared'),
('Why can nitrate estimates near zero be negative in BGC data?','go-bgc.org/data/data-faq'),
('What produces seasonal upwelling in the western Indian Ocean?','18/5967/2021'),
('What drives the eastward Wyrtki jets in the Indian Ocean?','17/1677/2021')]
records=[]
for q,key in queries+additional:
    start=time.perf_counter()
    hits=retrieve(q,limit=10,scientific=True)
    base=time.perf_counter()
    # Evaluate additive context against the same list length used for explanatory retrieval.
    plan=plan_evidence('Explain in detail '+q)
    combined=enrich(q,hits,plan)
    end=time.perf_counter()
    def match(rows):return next((i for i,h in enumerate(rows,1) if key.lower() in (h['source']+' '+h['url']).lower()),None)
    records.append(dict(q=q,key=key,old=match(hits),extended=match(combined),added=len(combined)-len(hits),base_s=base-start,added_s=end-base))
Path('reports/V10_search.json').write_text(json.dumps(records,indent=2))
for block in (records[:20],records[20:]):print(len(block),sum(bool(x['old']) for x in block),sum(bool(x['extended']) for x in block))
