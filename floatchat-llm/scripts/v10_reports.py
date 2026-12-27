"""Render checkpoint evidence without changing original replies."""
import json,statistics,hashlib,sqlite3,collections,sys
from pathlib import Path
R=Path('reports')
def read(name):
    return [json.loads(l) for l in (R/(name+'.jsonl')).read_text(encoding='utf8').splitlines()]
def get(prefix):
    return read(max(R.glob(prefix+'*.jsonl'),key=lambda p:p.stat().st_mtime).stem)
def report(name,lines):
    (R/('V10_'+name+'.md')).write_text('\n\n'.join(lines)+'\n',encoding='utf8')
def format_turn(q,r):
    return f"### {q}\n\n{r['answer']}\n\n_{r.get('calls',0)} Gemini requests · {r.get('elapsed_s','unrecorded')} s_"
def live_rows():
    return [(x['q'],x['reply']) for x in read('V10_release_live_dev')]+[(x['question'],x['response']) for x in get('V10_conversations_')[:10]+get('V10_compare_')]
def main():
    live=live_rows()
    demos=read('V10_demo')
    targeted=read('V10_targeted') if Path('reports/V10_targeted.jsonl').exists() else []
    for x in targeted:
        if x['id'].startswith('demo1.'):
            i=2+int(x['id'][-1])
            demos[i].update(answer=x['reply']['answer'],sources=len(x['reply']['sources']))
    demo=['# FloatChat demonstration guide','Run each numbered pair in a fresh chat. The replies below were captured in adjusted offline mode. Interactive charts are available in the app. For a shorter presentation, try 1, 4, 12, 13 and 16.']
    for x in demos:
        demo.append(('## '+str(x['id']+1)+'. ' if x['turn']==0 else '### Follow-up · ')+x['q']+'\n\n'+x['answer'])
    report('DEMO_GUIDE',demo)
    report('ACTUAL_RESPONSES',['# V10 actual conversations','The first batch is the Gemini-enabled development selection. The second uses the V9 science prompts. The last two conversations show the latest regional retests. Replies are unedited. Some use only local references.']+[format_turn(q,r) for q,r in live])
    checks=json.loads((R/'V10_checks_release.json').read_text())
    numeric=[x for x in checks if x.get('expect')]
    report('NUMERICAL_VALIDATION',['# Numerical validation',f"{len(numeric)} scope-driven pandas comparisons. {sum('numeric mismatch' in x['issues'] for x in numeric)} mismatches. The requested variable, basin, statistic and coordinate were set independently of the app. All use ±5 m or ±5 dbar. Counts and means or medians were checked against the adjusted Parquet levels with QC, sign, spike and range filters. This does not independently reprocess every source NetCDF file.",'Variables and checked turn counts\n\n'+str(dict(collections.Counter(x['expect']['v'] for x in numeric))),'[Independent reference values](V10_checks_release.json) · [Calculation script](../tests/v10_verify.py)','Other products and derived quantities retain existing regression checks. A full independent validation of every supported variable or uncertainty model is outstanding.'])
    evaluation=[]
    for q,r in live:
        h=r['sources']
        good=all(f'[{i}]' in r['answer'] and x.get('url','').startswith('https://') and x.get('evidence') and all(' '.join(p.split()) in ' '.join(x['text'].split()) for p in x['evidence']) for i,x in enumerate(h,1))
        evaluation.append(dict(q=q,calls=r.get('calls'),seconds=r.get('elapsed_s'),timings=r.get('timings_s'),scientific=bool(r['query'].get('science')) and not r.get('graph_only'),hits=len(h),source_check=bool(h and good),papers=sum(x.get('source_type')=='paper' for x in h),summary_only=bool(h and all(x['source'].endswith('-summary.txt') for x in h))))
    (R/'V10_live_checks.json').write_text(json.dumps(evaluation,indent=2))
    cited=[r for r in evaluation if r['hits']]
    report('SCIENTIFIC_VALIDATION',['# Scientific review',f"Of {len(live)} selected Gemini-enabled turns, {len(cited)} included science references. {sum(x['source_check'] for x in cited)} passed marker, HTTPS and exact saved-excerpt checks. {sum(bool(x['papers']) for x in cited)} used indexed papers and {sum(x['summary_only'] for x in cited)} used summaries exclusively.",'[Individual checks](V10_live_checks.json) · [Actual responses](V10_ACTUAL_RESPONSES.md)','These checks measure traceability. They cannot establish that every cited sentence entails every generated claim. Some excerpts are locally authored summaries. The citations should be opened for publication use.','The Bay of Bengal comparison draws on [Phillips et al.](https://doi.org/10.5194/os-17-1677-2021). Freshwater can suppress exchange with colder subsurface water. Upwelling off Somalia is regional and seasonal. Comparing mean temperature alone cannot apportion the causes. The 25 m observations and daily surface temperatures are different quantities.','The eddy example still tends to emphasize uncertainty over physical transport. Some generated statements repeat a mechanism or offer a definition without all requested qualifications. Independent expert review is pending.'])
    old=read('V10_baseline_dev')
    first={r['q']:r['reply'] for r in old}
    comparison=['# Response quality','Selected V9 offline baseline and V10 replies. Gemini availability is labelled because an online versus offline comparison cannot isolate a model improvement. No invented quality scores.','Rubric for manual review: 0 means wrong or omitted, 1 means correct but partial, 2 means direct, complete and appropriately scoped. Rate relevance, mechanisms, limitations, conversational continuity and citation support separately. These examples do not constitute a blind expert score.']
    for q,r in live[:8]:
        if q in first:comparison.extend(['## '+q,'**V9 offline**\n\n'+first[q]['answer'],'**V10 Gemini-enabled**\n\n'+r['answer'],f"{r['calls']} Gemini requests. Check whether each extra claim adds a mechanism and whether limitations are explicit."])
    for i in ['60.0','62.0','80.0']:
        a=next((x for x in read('V10_final_dev') if x['id']==i),None)
        if a and a['q'] in first:comparison.extend(['## Offline comparison · '+a['q'],first[a['q']]['answer'],a['reply']['answer'],'The new offline path selects the requested concept and retains its source. The mixed path separates the observed difference from a possible mechanism.'])
    report('RESPONSE_QUALITY',comparison)
    times=sorted(x['seconds'] for x in evaluation if x['seconds'] is not None)
    report('PERFORMANCE_REPORT',['# Performance',f"Selected run median {statistics.median(times):.2f} s. Slowest turn {max(times):.2f} s. These measurements include cold starts and concurrent evaluation. They are not deployment benchmarks.",'The per-turn timing fields include available planning, computation, retrieval, reranking, Gemini, verification and queue intervals. Nested intervals overlap. SQLite stores only limited timing and call metadata. The benchmark does not isolate memory use, cache hits or provider latency under production load.'])
    with sqlite3.connect('file:Data/runtime/gemini.sqlite?mode=ro',uri=True) as db:
        peak=db.execute('select max(n) from (select count(*) over(order by at range between 60 preceding and current row) n from attempts)').fetchone()[0]
    total=sum(x['calls'] for x in evaluation)
    report('API_USAGE',['# Gemini usage',f"{len(live)} selected Gemini-enabled turns used {total} attempts. {sum(x['calls']==0 for x in evaluation)} used none. Maximum calls on a turn was {max(x['calls'] for x in evaluation)}. Recorded rolling-minute peak in the shared ledger was {peak}. Earlier diagnostics are excluded from the turn totals.",'All provider calls use the existing client and workspace queue. The queue cannot see independent installations. The daily budget depends on the configured limit and provider errors. Retrying with the same label resumes checkpointed tests only when the revision matches. No billing changes or additional providers.'])
    search=json.loads((R/'V10_search.json').read_text())
    report('RETRIEVAL_EVALUATION',['# Retrieval evaluation','The existing top ten are retained and up to three extra passages are added for detailed questions. Comparing a larger pool is not a fixed-k ranking test.',*[f"{label} · {sum(bool(x['old']) for x in rows)} of {len(rows)} target sources in the original ten and {sum(bool(x['extended']) for x in rows)} in the expanded candidate pool." for label,rows in [('Legacy',search[:20]),('New library discovery',search[20:])]],'The eight new questions were selected for the new sources and do not estimate open-domain accuracy. [Ranks and timings](V10_search.json)'])
    for name,g in [('CONVERSATION_EVALUATION','dev'),('HOLDOUT_RESULTS','holdout')]:
        selected=[x for x in checks if x['group']==g]
        rerun=read('V10_final_'+g)
        report(name,['# '+name.replace('_',' ').title(),f"{len(selected)} turns in the full offline pass. Issues flagged by automated checks: {dict(collections.Counter(i for x in selected for i in x['issues']))}. {sum('numeric mismatch' not in x['issues'] for x in selected if x.get('expect'))} checked numerical requests matched the independent calculation.",f"After diagnosis, {len(rerun)} science-related turns were repeated. {sum(bool(x['reply']['sources']) for x in rerun)} returned sources. This is a retest after inspection, not an untouched blind score.",'The holdout was frozen before implementation. Both sets were created by the same developer. Short amendments and graph turns repeat across contexts. Human judgement of every explanation remains outstanding.'])
    print(len(live),total,peak,len(cited),sum(x['source_check'] for x in cited),len(demos))
if __name__=='__main__':main()
