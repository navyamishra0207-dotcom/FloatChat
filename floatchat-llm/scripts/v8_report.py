"""Collect traceability and engineering checks. No remote calls or LLM scoring."""
from pathlib import Path
from collections import Counter
import hashlib,sqlite3,json,re,statistics
from contextlib import closing
import numpy as np
from rag import INDEX
from retrieval_v8 import method_passages
from gemini_pacing import connect
R=Path('reports')
def load(label):
    f=R/f'V8_{label}.jsonl'
    return [json.loads(l) for l in f.read_text(encoding='utf8').splitlines()] if f.exists() else []

def audit(rows,db):
    flags=[];n=0
    methods=json.loads(Path('knowledge_base/v8_methods.json').read_text(encoding='utf-8-sig'))
    for row in rows:
        r=row['response']
        ids={int(i) for i in re.findall(r'\[(\d+)\]',r['answer'])}
        if ids!=set(range(1,len(r['sources'])+1)):flags.append([row['id'],'numbering'])
        for h in r['sources']:
            if h['source'].startswith('v8_methods/'):
                docs=[b for title,url,b,tags in methods if url==h['url'] and title in h['source']]
            else:
                docs=[b for b, in db.execute('select body from docs where source=? and url=? and page is ?',(h['source'],h['url'],h.get('page')))]
            for quote in h.get('evidence',[]):
                n+=1
                if not any(' '.join(quote.split()) in ' '.join(b.split()) for b in docs):
                    flags.append([row['id'],'excerpt',h['source']])
        if r.get('graph_only') and r.get('calls'):flags.append([row['id'],'graph cost'])
    return dict(turns=len(rows),with_sources=sum(bool(x['response']['sources']) for x in rows),
                numeric=sum(bool(x['response']['result']) for x in rows),excerpts=n,flags=flags,
                calls=sum(x['response'].get('calls',0) for x in rows),p95_seconds=round(float(np.percentile([x['seconds'] for x in rows],95)),3),
                provider_fallbacks=sum(x['response']['answer'].startswith('Gemini is unavailable') for x in rows))
def main():
    labels=['baseline','final','release','live','theory','mixed','focus','verified']
    report={}
    combined={}
    with closing(sqlite3.connect(INDEX.as_uri()+'?mode=ro',uri=True)) as db:
        for label in labels:
            rows=load(label)
            if not rows:continue
            report[label]=audit(rows,db)
            if label!='baseline':
                for row in rows:combined[row['id']]=dict(row,run=label)
        report['latest']=audit(list(combined.values()),db)
    with closing(connect()) as db:
        report['ledger_peak_60s']=db.execute('select max(n) from (select count(*) over(order by at range between 60 preceding and current row) n from attempts)').fetchone()[0]
    report['benchmark_sha256']=hashlib.sha256(Path('tests/v8_benchmark.txt').read_bytes()).hexdigest()
    files=[p for p in Path('src').glob('*.py')]+[Path('app.py'),INDEX,Path('knowledge_base/v8_methods.json'),Path('knowledge_index/v8_windows.db')]
    report['release_files']={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in files if f.exists()}
    report['status']={'scope':'staged regression and traceability, not independent scientific validation','ground_truth':'V8_sampling_audit.csv and pandas reconstruction on the prepared data','manual_review':'pending external faculty review'}
    report['total_completed_calls']=sum(report[label]['calls'] for label in labels if label in report)
    report['total_live_turns']=sum(report[label]['turns'] for label in labels[3:] if label in report)
    lines=['# FloatChat V8 conversation log','Latest recorded version per turn. Each entry names its run. The release offline pass covers all 40 conversations. The live, theory, mixed, focus and verified logs use the Gemini-enabled workflow, including locally resolved follow-ups. Earlier attempts are retained separately. These are actual replies, not endorsements of scientific completeness.']
    for i in range(1,41):
        lines.append(f'## Conversation {i}')
        for j in range(1,4):
            x=combined.get(f'{i}.{j}')
            if not x:continue
            r=x['response']
            lines.extend([f"### {x['id']} · {x['q']}",f"_{x['run']} · {r.get('calls',0)} Gemini calls_",r['answer']])
    (R/'V8_RESPONSES.md').write_text('\n\n'.join(lines),encoding='utf8')
    (R/'V8_QUALITY.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    for k in labels+['latest']:
        if k in report:print(k,report[k])
    print('Peak',report['ledger_peak_60s'])
if __name__=='__main__':main()
