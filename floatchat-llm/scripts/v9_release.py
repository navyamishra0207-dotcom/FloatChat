"""Write a reviewable snapshot of source, data and evaluation fingerprints."""
from pathlib import Path
import hashlib,json,sys,sqlite3
from datetime import datetime,timezone

def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
    live=Path(sys.argv[1])
    turns=[json.loads(l) for l in live.read_text(encoding='utf8').splitlines()]
    assert len(turns)==10 and len({r['digest'] for r in turns})==1
    files=[Path('app.py'),Path('requirements.txt'),Path('knowledge_index/search.db'),live,
           Path('tests/fixtures/v9_holdout.json'),Path('knowledge_base/v9_methods.json'),
           Path('knowledge_base/v9_paper_facets.json'),Path('reports/V9_replay_final.jsonl'),
           Path('reports/V9_hold_final.jsonl'),Path('reports/V9_search.json')]
    for folder,mask in [('src','*.py'),('scripts','v9*.py'),('tests','*v9*.py'),('Data/processed/adjusted','*checked.parquet'),
                        ('Data/v9_core','*.parquet'),('Data/v8_inventory','*.parquet'),
                        ('Data/v9_core','manifest.json'),('Data/v8_inventory','manifest.json')]:
        files.extend(sorted(Path(folder).glob(mask)))
    with sqlite3.connect('file:Data/runtime/gemini.sqlite?mode=ro',uri=True) as db:
        peak=db.execute('select max(n) from (select count(*) over (order by at range between 60 preceding and current row) n from attempts)').fetchone()[0]
    summary=dict(created_utc=datetime.now(timezone.utc).isoformat(),revision=turns[0]['digest'],peak_in_local_ledger=peak,
        gemini_requests=sum(x['response']['calls'] for x in turns),sha256={p.as_posix():sha(p) for p in files})
    Path('reports/V9_manifest.json').write_text(json.dumps(summary,indent=2))
    lines=['# FloatChat V9 conversation review','Actual replies from the Gemini-enabled evaluation. Local answers and graph reuse are included. Graphs are rendered in Streamlit.','']
    for t in turns:
        r=t['response']
        lines.extend(['## '+t['key']+' · '+t['question'],'',r['answer'],'',f"_{r['calls']} Gemini requests · {r['elapsed_s']} s_",''])
    Path('reports/V9_RESPONSES.md').write_text('\n'.join(lines),encoding='utf8')
    print('Fingerprinted',len(files),'files. Ledger peak',peak)
if __name__=='__main__':main()
