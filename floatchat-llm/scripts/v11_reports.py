"""Build V11 evaluation artifacts from saved outputs. No providers and no scores inferred from fluency."""
import json,statistics,re,hashlib,ast
from collections import Counter
from pathlib import Path
from synthesis_v11 import publication
R=Path('reports')
def path(s,ext='md'):return R/('V11_'+s+'.'+ext)
def write(s,text):path(s).write_text('# '+s.replace('_',' ').title()+'\n\n'+text.strip()+'\n',encoding='utf8')
def save(s,obj):path(s,'json').write_text(json.dumps(obj,indent=2,ensure_ascii=False),encoding='utf8')
def rows(s):return list(map(json.loads,path(s,'jsonl').read_text(encoding='utf8').splitlines()))
def number(t):return t['reply'].get('calls',0)
def byid(d):return {t['id']:t for t in d}
def transcript(t):
    r=t['reply']
    return f"### {t['q']}\n\n{r['answer']}\n\n_{t['id']} · {number(t)} Gemini attempts · {t['seconds']:.2f} s_\n\n"
def stats(d):
    times=[t['seconds'] for t in d]
    return f"{len(d)} turns, {len({t['q'] for t in d})} distinct question strings. Median {statistics.median(times):.2f} s, maximum {max(times):.2f} s. {sum(number(t) for t in d)} recorded Gemini attempts."
def ids(r):
    return [o.get('result_id') for x in r['result'] for o in x['outputs']]
def assess(d):
    results=[]
    last={}
    for t in d:
        c,r=t['category'],t['reply']
        q=t['q']
        i=t['id'].split('.')[0]
        hits=r['sources']
        text=r['answer']
        findings=[]
        if r.get('error') or not text:findings.append('exception')
        if r.get('timings_s',{}).get('evidence_failure'):findings.append('science exception')
        if c in ('numeric','range','typo','comparison','statistics','mixed','graph','followup') and not r['result']:findings.append('no calculation')
        if c in ('unsupported','ambiguous') and r['result']:findings.append('unexpected calculation')
        if c in ('concept','science','mixed','premise') and not hits:findings.append('missing scientific evidence')
        if c=='graph' and (not r.get('graph_only') or ids(r)!=last.get(i) or number(t)):findings.append('graph reuse')
        if r['result']:last[i]=ids(r)
        for n,h in enumerate(hits,1):
            if (f'[{n}]' not in text or not h.get('url','').startswith('https://') or not h.get('evidence') or
                any(not e or ' '.join(e.split()) not in ' '.join(h['text'].split()) for e in h['evidence'])):
                findings.append('marker or excerpt')
                break
        if 'Gemini is unavailable' in text:findings.append('provider unavailable')
        if t['category']=='range' and 'what pressure' in q and r['result'] and r['result'][0]['plan'].get('output')!='pressure':findings.append('inverse coordinate')
        if 'meteres' in q and r['result']:
            m=re.search(r'(\d+) meteres',q)
            if m and r['result'][0]['plan'].get('depth')!=float(m[1]):findings.append('depth')
        results.append(dict(id=t['id'],category=c,issues=findings,calls=number(t),seconds=t['seconds'],sources=len(hits),publications=len({publication(h['url']) for h in hits}),summaries=sum(h['source'].endswith('-summary.txt') for h in hits),result_ids=ids(r),reused=r.get('reused',False)))
    return results
def diagnostics(a):
    return f"{sum(bool(x['issues']) for x in a)} flagged turns. "+str(dict(Counter(x for t in a for x in t['issues'])))
def audit():
    out=[]
    for directory in ['src','scripts','tests','.']:
        for p in sorted(Path(directory).glob('*.py')):
            tree=ast.parse(p.read_bytes())
            out.append(dict(file=p.as_posix(),lines=len(p.read_bytes().splitlines()),functions=[n.name for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))],broad_exceptions=sum(1 for n in ast.walk(tree) if isinstance(n,ast.ExceptHandler) and (not n.type or getattr(n.type,'id','')=='Exception')),sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    save('code_inventory',out)
    print(len(out),'Python files',sum(x['lines'] for x in out))
    docs=json.loads((R/'V10_DOCUMENT_MANIFEST.json').read_text(encoding='utf8'))
    p=Path('knowledge_base/v11_glossary.json')
    for title,url,body in json.loads(p.read_text(encoding='utf8')):
        docs.append(dict(file=p.name,title=title,url=url,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),type='local reference note',authors=None,year=None,doi=publication(url) if publication(url).startswith('10.') else None,access='V11 source review 2026-12-26, project host date',license='Check original source before redistribution',purpose='definition and evidence recovery',indexed_passages=1,issues=['Paraphrased summary, not original full text'],topics=title))
    docs.extend(json.loads(path('sources','json').read_text(encoding='utf8')))
    save('DOCUMENT_MANIFEST',docs)
    return len(docs)
def main():
    n=audit()
    base=rows('baseline_dev')
    pilot=rows('pilot_dev')
    dev=rows('candidate_dev')
    hold=rows('candidate_holdout')
    live=rows('live_dev')+rows('resumed_dev')
    if path('confirm_dev','jsonl').exists():live+=rows('confirm_dev')
    assert len(dev)==529 and len(hold)==100
    path('BASELINE_RESULTS','jsonl').write_bytes(path('baseline_dev','jsonl').read_bytes())
    write('BASELINE_RESPONSES','V10 offline, captured before application changes. '+stats(base)+'\n\n'+''.join(map(transcript,base)))
    write('ACTUAL_RESPONSES','Gemini enabled during development. Includes earlier revisions, partial replies and local routes. IDs are fixture positions. Repeated IDs are retests. The raw JSONL records contain plans, context, timings and result data.\n\n'+''.join(map(transcript,live)))
    comparisons=[]
    revised=byid(dev)
    for t in base:
        u=revised[t['id']]
        old=t['reply']['answer']
        new=u['reply']['answer']
        if old==new and len(comparisons)>=35:continue
        if t['category'] in ['numeric','comparison','mixed','range','statistics','typo','followup','graph']:
            if not t['reply']['result'] and u['reply']['result']:reason='The old route lost a supported task. Check the restored filters and units in the saved query. The reference audit covers only marked numerical cases.'
            elif 'sample means' in new.lower():reason='The headline now labels the estimator when the sampling choice matters. The values still describe an uneven sample.'
            elif t['category']=='graph':reason='Check graph result identifiers against the preceding calculation. A reused ID cannot certify visual quality.'
            else:reason='Check the reported scope, estimate and cautions against the recorded task. No gain in scientific accuracy is inferred from a wording change.'
        elif t['category'] in ('ambiguous','unsupported'):reason='Check that unsupported scope does not run an unintended computation. A clarification can still require another turn.'
        else:reason='Review whether the new lead addresses the requested concept. The numbered passages are evidence anchors. Exact source matching alone cannot validate interpretation.'
        if old==new:reason='Unchanged control. '+reason
        comparisons.append((old==new,'## Turn '+t['id']+'\n\n**V10 offline**\n\n'+transcript(t)+'**V11 offline**\n\n'+transcript(u)+reason+'\n\n'))
    write('BEFORE_AND_AFTER','Comparable offline executions. Changed replies first, followed by controls. Each is unedited.\n\n'+''.join(s for _,s in sorted(comparisons)))
    for group,d in [('development',dev),('holdout',hold),('live',live),('baseline',base),('first_dev',rows('first_dev')),('first_holdout',rows('first_holdout'))]:
        a=assess(d)
        save('checks_'+group,a)
        print(group,stats(d),diagnostics(a))
    write('CONVERSATION_EVALUATION',stats(dev)+'\n\n'+str(dict(Counter(x['category'] for x in dev)))+'\n\n'+diagnostics(assess(dev))+'\n\n45 multi-turn development conversations including six of 12 turns. Graph checks compare every output identifier and request count. Long conversations include a return to an earlier comparison and undo. Some follow-up wording repeats across different contexts. A nonempty result alone does not prove correct context. See [individual checks](V11_checks_development.json).')
    write('HOLDOUT_RESULTS','Before corrective work on the frozen set, '+diagnostics(assess(rows('first_holdout')))+'\n\nAfter investigation, '+stats(hold)+' '+diagnostics(assess(hold))+'\n\nThe initial failure to understand “contrast” cascaded through all ten four-turn conversations. The final run is a retest. The same developer authored the prompts. Independent blind evaluation is still needed. The challenge category mixes unsupported measurements with scientific questions and is excluded from the automatic source requirement. Read [the full replies](V11_candidate_holdout.jsonl).')
    a=assess(live)
    cited=[r for r in a if r['sources']]
    write('CITATION_VALIDATION',f"{len(cited)} of {len(a)} Gemini-enabled turns included science markers. {sum('marker or excerpt' not in r['issues'] for r in cited)} passed marker, HTTPS and excerpt checks. {sum(r['summaries']==r['sources'] for r in cited)} used only reference notes. A reference note is locally paraphrased and must be compared with the original before publication. Counts are per reply and include retests. DOI and article links can share one publication identity. Checks cannot prove causal or geographical validity.")
    write('SCIENTIFIC_VALIDATION','Development science, premise, concept and mixed replies with sources out of eligible turns\n\n'+str(sum(bool(t['reply']['sources']) for t in dev if t['category'] in ('science','premise','concept','mixed')))+' / 155. The remaining evidence gaps are listed below. This is coverage, not an accuracy score.\n\n'+'\n'.join('- '+t['q'] for t in dev if t['category'] in ('science','premise','concept','mixed') and not t['reply']['sources'])+'\n\nThe offline holdout exposed a wrong-topic failure on requests for limitations. Earlier replies could substitute microbial breakdown for a breakdown of a relationship. Retests preserved in the reports directory. Human grading remains pending.')
    write('API_USAGE','V10 pilot '+stats(pilot)+'\n\nV11 selected Gemini-enabled workflows '+stats(live)+f" {len(set(t['id'] for t in live))} distinct fixture turns, {sum(not number(t) for t in live)} local or cached, {max(map(number,live))} maximum recorded attempts per turn. These totals exclude interrupted attempts. No other external LLM. Cross-process pacing is local to the same workspace. No global budget exists across laptops. Check the ledger for attempts and provider metadata. Do not sum overlapping cohorts as unique prompts.")
    write('PERFORMANCE_REPORT','V10 offline sample '+stats(base)+'\n\nSame questions on V11 '+stats([revised[t['id']] for t in base])+'\n\nV11 offline '+stats(dev)+'\n\nV11 Gemini enabled '+stats(live)+'\n\nThese runs include parallel workloads and cold starts. Per-stage timings overlap. No production throughput, API billing or memory claim follows from this sample.')
    # Use complete two-turn sequences with a real follow-up, never a fabricated answer.
    chats=[]
    for i in range(355,400):
        pair=[revised[f'{i}.{j}'] for j in (0,1)]
        if not all(t['reply']['result'] and t['reply']['result'][0]['outputs'][0]['rows'] for t in pair):continue
        chats.append((any('No matching' in t['reply']['answer'] or 'No shared' in t['reply']['answer'] for t in pair),i,pair))
    selected=sorted(chats)[:30]
    write('DEMO_GUIDE','Start each pair in a new adjusted chat. These are actual offline replies. The initial comparisons include data limitations. For a deeper discussion use the additional research examples below.\n\n'+''.join(f"## Pair {j+1}\n\n"+''.join(map(transcript,p)) for j,(_,i,p) in enumerate(selected))+'## Science and limitations\n\n'+''.join(transcript(revised[f'{i}.0']) for i in [0,3,8,9,17,38,40,43,50,73,145,153,306,320])+'Try asking about a mechanism with incomplete evidence, a historical coordinate change or the effect of sampling. Explain where the archive ends. The app may abstain or give partial context.')
    data=json.loads(path('retrieval_release','json').read_text())
    table=['| Stage | R@1 | R@5 | R@10 | P@10 | MRR | Mean within-list duplicate fraction |','|---|---:|---:|---:|---:|---:|---:|']
    for k in ['before','after']:
        ranks=[r[k]['rank'] for r in data]
        a1,a5,a10=[sum((n or 100)<=i for n in ranks) for i in [1,5,10]]
        table.append(f"| {k} | {a1}/28 | {a5}/28 | {a10}/28 | {a10/280:.3f} | {statistics.mean(1/n if n else 0 for n in ranks):.3f} | {statistics.mean(r[k]['duplicate_fraction'] for r in data):.3f} |")
    write('RAG_EVALUATION','\n'.join(table)+'\n\nOne named target per question, so precision treats all other papers as unlabelled negatives. This is a fixed cutoff component test of base retrieval versus supplementation and reranking, not a human assessment of all relevant evidence. Twenty legacy and eight supplemental queries come from V10. Preserving the strongest initial candidate recovered first-position recall after a pilot regression. See [ranks](V11_retrieval_release.json).')
    write('KNOWLEDGE_AUDIT',f'{n} catalog rows include new attributed notes and prior sources. See [V10 coverage](V10_KNOWLEDGE_AUDIT.md) and [updated manifest](V11_DOCUMENT_MANIFEST.json). Mechanics, instrument definitions, physical variables and sampling have usable coverage. Specific regional attribution, deep process rates, unusual sensors and interannual mechanisms remain uneven. Several original sources lack DOI metadata. Table, figure and equation extraction are not independently audited. No bulk data replacement or automatic rights clearance.')
if __name__=='__main__':main()
