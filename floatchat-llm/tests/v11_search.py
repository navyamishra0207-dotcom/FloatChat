"""One predeclared positive per query. Compare equal top-k, not the entire enlarged pool."""
import time,json,statistics
from pathlib import Path
from rag import retrieve
from evidence_v10 import supplemental
from synthesis_v11 import publication,diversify
items=json.loads(Path('reports/V10_search.json').read_text(encoding='utf8'))
scores=[]
for item in items:
    q,key=item['q'],item['key'].lower()
    start=time.perf_counter()
    hits=retrieve(q,limit=10,scientific=True)
    elapsed=time.perf_counter()
    updated=diversify(hits+supplemental(q,4),q,10)
    end=time.perf_counter()
    def metrics(group):
        rank=next((i for i,h in enumerate(group,1) if key in (h['source']+' '+h['url']).lower()),None)
        urls=[publication(h['url']) for h in group]
        return dict(rank=rank,distinct=len(set(urls)),count=len(group),duplicate_fraction=1-len(set(urls))/max(len(group),1),sources=urls)
    scores.append(dict(q=q,key=key,before=metrics(hits),after=metrics(updated),legacy_s=elapsed-start,full_s=end-start))
Path('reports/V11_retrieval_release.json').write_text(json.dumps(scores,indent=2))
for key in ('before','after'):
    print(key,[sum((r[key]['rank'] or 100)<=n for r in scores) for n in (1,5,10)],statistics.mean(1/r[key]['rank'] if r[key]['rank'] else 0 for r in scores))

