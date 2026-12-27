"""Typed amendments for analytical turns. Unrecognized clauses stay with the main planner."""
import re
from analytics import Task,Plan,NAMES,BIO
from planner import local,normalize,ALIASES

OPTIONS=[
    (r'(?:giving |give |with )?(?:each|every) (float|reading|profile|month)(?: counts?)? equal(?:ly)?(?: weight| importance)?', 'weighting',None),
    (r'(?:using |with |by )?(?:equal(?:ly)? weight(?:ed)? (?:per |by |to each )?|by )(float|reading|profile|month)s?', 'weighting',None),
    (r'(float|reading|profile|month)[ -]weighted','weighting',None),
    (r'(?:only |using |use |to )?(?:shared|matching|overlapping|common) (?:calendar )?months(?: only)?|(?:only )?months (?:sampled|observed) in both (?:seas|basins)','common',True),
    (r'(?:include |use )?all (?:available )?months','common',False),
    (r'(?:using |in |with |only include floats in )?delayed[ -]mode(?: data)?(?: only)?','delayed',True),
    (r'include adjusted mode(?: too)?','delayed',False),
    (r'(?:(?:using|with) )?at least (\d+) floats','minimum_floats',None)]
def amendments(s):
    edits={}
    for pattern,k,val in OPTIONS:
        m=re.search(r'\b(?:'+pattern+r')\b',s)
        if not m:continue
        edits[k]=val if val is not None else (int(m[1]) if k=='minimum_floats' else m[1])
        s=(s[:m.start()]+' '+s[m.end():]).strip(' ,')
    return ' '.join(s.split()),edits

def prior_task(history):
    if not history:return
    plan=history[-1]['plan']
    tasks=plan.get('tasks') or plan.get('anchor')
    if tasks and len(tasks)==1 and not tasks[0].get('year_from'):return tasks[0]

def amend(old,**kw):
    try:return Plan(tasks=[Task.model_validate({**old,**kw})])
    except ValueError:return Plan(message='That change needs a single regional Argo mean with compatible filters. Which measurement and region should I use?')

def interpretation(q,history,window):
    raw=q.lower().strip(' ?.!')
    s=normalize(q)
    old=prior_task(history)
    if not re.search(r'\b(?:why|how|explain|what causes)\b',raw) and re.search(r'\b(?:in|of|for|over) (?:the )?(?!(?:the|arabian|both|two|these|each|same|other|bay of bengal)\b)[a-z]+(?: [a-z]+)? (?:sea|ocean|gulf)\b',raw):
        return Plan(message='This installation covers the Arabian Sea and Bay of Bengal. Which should I use?')
    from constraints_v9 import intercept,months
    amended=intercept(q,old,window)
    if amended:return amended
    if 'isotherm' not in raw and re.search(r'\b2026\b',s) and any(re.search(r'\b'+re.escape(k)+r'\b',s) for k,v in ALIASES.items() if v in BIO|{'temperature','salinity','depth_m','pressure'}):
        if re.search(r'\b(?:19\d\d|20(?!26)\d\d)\b',s):
            return Plan(message='The 2026 Argo release is separate. Ask for 2026 alone or select a period through 2025.')
        # Parse with the existing full-year grammar, then validate every field against the new extract.
        base,changes=amendments(raw)
        p=local(base.replace('2026','2025'),[],window)
        if p and p.tasks and all(set(x.variables)<=BIO|{'temperature','salinity','depth_m','pressure'} and x.start and x.end and x.start.startswith('2025') and x.end.startswith('2025') for x in p.tasks):
            try:
                tasks=[Task.model_validate({**x.model_dump(exclude_none=True),**changes,'start':'2026'+x.start[4:],'end':'2026'+x.end[4:]}) for x in p.tasks]
                return Plan(tasks=tasks,science=p.science.replace('2025','2026') if p.science else None)
            except ValueError:pass
        return Plan(message='For 2026, ask for one available Argo measurement such as oxygen, pH, nitrate, chlorophyll or backscatter, with a region and optional depth.')
    if history and not old and history[-1]['plan'].get('science'):
        previous=history[-1]['plan']['science'].split('\nPrevious question')[0]
        if re.match(r'^(?:would|could|where does|can this|can that|does|do they|is a|how (?:would|does this|does that)|what (?:if|changes|about|happens))\b',raw) and not re.search(r'\b(?:mean|average|median|plot|graph|compare|\d+\s*(?:m|dbar))\b',s):
            if len(raw.split())<=18 and (re.search(r'\b(?:that|this|it|first|same|they|below|also|would|changes|matter)\b',raw) or raw.startswith(('is a ','does a ','where does '))):
                return Plan(science=(q+'\nPrevious question for context only: '+previous)[:1800])
    if history and not old and history[-1]['plan'].get('message'):
        rejected=normalize(history[-1]['question'])
        # Change one rejected slot, then run all ordinary scope and QC validation again.
        change=re.fullmatch(r'(?:(?:i meant|and|how about|what about|use|at|in|for) )*(\d+(?:\.\d+)?)\s*(m|dbar)?(?: instead)?',s)
        if change:
            n,u=change.groups()
            pattern=r'\b\d+(?:\.\d+)?\s*(?:m|dbar)\b' if u else r'\b(?:19|20)\d\d\b'
            if len(re.findall(pattern,rejected))==1:
                return local(re.sub(pattern,n+' '+u if u else n,rejected),[],window)
        fix=re.fullmatch(r'(?:i meant|what about|use) (?:the )?(?:actual )?(.+)',s)
        if fix:
            part=fix[1]
            if part in ALIASES and 'seas' in rejected:
                return local(re.sub(r'\b(?:the|both) seas\b',part+' in both seas',rejected),[],window)
            basin=next((k for k in ('bay of bengal','arabian sea') if k in part),None)
            if basin and ' in ' in rejected:
                return local(rejected.split(' in ')[0]+' in '+part,[],window)
            region=next((k for k in ('bay of bengal','arabian sea') if k in rejected),None)
            if region and re.fullmatch(r'surface (?:rainfall|precipitation) in 20\d\d',part):
                return local('mean rainfall in '+region+' in '+part[-4:],[],window)
            if region and re.fullmatch(r'20\d\d mean at \d+\s*(?:m|dbar)',part):
                found=[k for k in ALIASES if re.search(r'\b'+re.escape(k)+r'\b',rejected)]
                if len(found)==1:return local('mean '+found[0]+' in '+region+' '+part[10:]+' in '+part[:4],[],window)
    if old and re.fullmatch(r'(?:what is (?:the )?uncertainty|is (?:this|that|it) sensitive to sampling|how sensitive is (?:this|that) to sampling)',raw):
        return amend(old)
    if old and re.fullmatch(r'(?:plot|graph|show)(?: the)? samples',raw):
        return amend(old)
    if re.search(r'\bminus \d+ (?:m|metres?|meters?|dbar)\b',raw):
        return Plan(message='Depth and pressure must be nonnegative. Which level should I use?')
    if re.search(r'\bisotherm\b',raw) and re.search(r'\d',raw):
        match=re.search(r'(?<![\d.])(-?\d{1,2}(?:\.\d+)?)\s*(?:°\s*c?|degrees?(?: celsius)?|c)?\s*isotherm\b',raw)
        if not match or re.search(r'\b(?:dbar|feet|fahrenheit|monthly|yearly|winter|summer|season|monsoon|from|between|except)\b',raw):
            return Plan(message='Specify a single Celsius isotherm, region and optional calendar year for a crossing depth in metres.')
        years=re.findall(r'\b(?:19|20)\d\d\b',s)
        regions=[r for r in ('Arabian Sea','Bay of Bengal') if r.lower() in s]
        if not regions and 'both seas' not in s:
            return Plan(message='Which region should I use for the isotherm?')
        if len(years)>1 or any(not 2005<=int(y)<=2026 for y in years):
            return Plan(message='Please select one year from 2005–2025.')
        dates=dict(start=years[0]+'-01-01',end=years[0]+'-12-31') if years else {}
        return Plan(tasks=[Task(kind='inverse',variables=['temperature'],target=float(match[1]),regions=regions,months=months(raw),
            statistic='mean' if re.search(r'\b(mean|average)\b',raw) else 'median',
            crossing='deepest' if 'deepest' in s else 'shallowest',**dates)])
    if old and s in ('m','metres','meters','dbar','decibars') and history[-1]['plan'].get('message'):
        nums=re.findall(r'\b\d+(?:\.\d+)?\b',history[-1]['question'])
        if len(nums)==1 and float(nums[0])<=2000:
            u=s in ('dbar','decibars')
            return amend(old,depth=None if u else float(nums[0]),pressure=float(nums[0]) if u else None,tolerance=None)
    if old and old.get('crossing') and re.fullmatch(r'(?:use )?(?:the )?(deepest|shallowest)(?: crossing)?(?: instead)?',raw):
        return amend(old,crossing='deepest' if 'deepest' in raw else 'shallowest')
    if old and re.fullmatch(r'(?:use |with )?(?:area[ -]weighted |equal weight per )?(?:grid|grid cells?|sampled cells?)(?: weighting)?',raw):
        return amend(old,weighting='grid')
    base,edits=amendments(raw)
    if edits:
        if old and re.fullmatch(r'(?:(?:and|what|if|about|now|use|instead|please|only|compare|restrict|to|then|the|using|with|how|would|it|change|for|this|same|again|include) *)*',base):
            return amend(old,**edits)
        p=local(base,history,window) if base else None
        if p and len(p.tasks)==1 and not p.science:
            return amend(p.tasks[0].model_dump(exclude_none=True),**edits)
        return Plan(message='Please specify a single Argo variable, region and optional level for this weighting or coverage selection.')
    if old:
        if re.fullmatch(r'(?:which (?:sea|region) (?:is|was) higher in (?:each|every) year|compare (?:by|each) year)',raw):
            if old.get('group_by')==['region'] and not old.get('common') and old.get('weighting','reading')=='reading':
                return amend(old,group_by=['region','year'])
        if re.fullmatch(r'(?:how many (?:unique )?floats (?:contributed|were used)|(?:is there |what is the )?(?:temporal|monthly) overlap)',raw):
            if old.get('statistic','mean')=='mean' and old.get('variables',[None])[0] in BIO|{'temperature','salinity'}:
                return amend(old)
        change=re.fullmatch(r'(?:(?:i meant|instead|and|now|what about|how about|change (?:pressure|depth) to|use|at|to|in|for|same for) )*(\d+(?:\.\d+)?)\s*(m|dbar)?(?: instead)?',s)
        if change:
            num,u=change.groups()
            if u:
                if old.get('crossing'):return Plan(message='Do you want a new target temperature or a measurement at that level?')
                return amend(old,depth=float(num) if u=='m' else None,pressure=float(num) if u=='dbar' else None,tolerance=None)
            if len(num)==4 and 2005<=float(num)<=2025+int(set(old['variables'])<=BIO):
                return amend(old,start=num+'-01-01',end=num+'-12-31')
            if float(num)<=2000:return Plan(message='Do you mean a depth in metres or a pressure in dbar?')
        if raw in ('does that prove the cause','can this establish causation','does the evidence support that','does this prove causation') or re.match(r'prove (?:that )?.+ caused (?:this|the) difference',raw):
            return Plan(message='These observations alone cannot establish cause. A causal assessment would need comparable sampling and independent evidence for the proposed mechanism.')
    if re.fullmatch(r'(?:return|go back) to (?:the )?(?:first|original) (?:result|comparison|question)',raw):
        first=next((x['plan']['tasks'] for x in history if x['plan'].get('tasks')),None)
        if first:return Plan(tasks=first)
    if re.search(r'\b(?:how many unique floats|number of distinct floats)\b',s):
        field=next((v for k,v in ALIASES.items() if re.search(r'\b'+re.escape(k)+r'\b',s)),None)
        regions=[r for r in ('Arabian Sea','Bay of Bengal') if r.lower() in s]
        if field in BIO|{'temperature','salinity'} and regions:
            rest=re.split(r'\b(?:measured|recorded|observed)\b',s)
            if len(rest)==2:
                p=local('mean '+rest[1],[],window)
                if p and len(p.tasks)==1:return amend(p.tasks[0].model_dump(exclude_none=True),statistic='floats')
    if re.search(r'\b(why|how)\b',s) and 'both seas' in s and re.search(r'\d+\s*(m|dbar)\b',s):
        fields={v for k,v in ALIASES.items() if v in BIO|{'temperature','salinity'} and re.search(r'\b'+re.escape(k)+r'\b',s)}
        level=re.findall(r'\b(\d+(?:\.\d+)?)\s*(m|dbar)\b',s)
        if len(fields)==1 and len(level)==1 and not re.search(r'\b(?:season|during|year|monsoon|20\d\d|winter|summer|trend|higher|lower|without)\b',s):
            n,u=level[0]
            if float(n)<=2000:
                return Plan(tasks=[Task(variables=list(fields),group_by=['region'],**{'depth' if u=='m' else 'pressure':float(n)})],science=q[:1800])
    return None


def premise(q,prior):
    if not prior or len(prior.get('result',[]))!=1:return
    items=prior['result'][0]['outputs']
    if len(items)!=1 or 'sensitivity' not in items[0]:return
    audit=items[0]['sensitivity']
    if len(audit['regions'])!=2:return
    from copy import deepcopy
    a,b=audit['regions'].values()
    higher=a[audit['weighting']]>b[audit['weighting']]
    claims_as_higher=('arabian' in q.lower())!=bool(re.search('lower|cooler|colder',q,re.I))
    if claims_as_higher!=higher or a[audit['weighting']]==b[audit['weighting']] or not audit['common_months']:
        r=deepcopy(prior)
        r.update(answer='The previous comparison does not support that premise.\n\n'+prior['answer'],calls=0,reused=True)
        return r

def stamp(r,revision):
    import hashlib,json
    for item in r['result']:
        for out in item['outputs']:
            body=json.dumps([item['plan'],out['variable'],out['rows'],revision],sort_keys=True,default=str)
            out['result_id']=hashlib.sha256(body.encode()).hexdigest()[:16]
    for h in r['sources']:
        h['source_type']='reference note' if h.get('source','').endswith('-summary.txt') else ('paper' if h.get('source','').startswith('research_papers/') else 'document')
        h['passage_hash']=hashlib.sha256(h.get('text','').encode()).hexdigest()

def brief_science(previous,topic,one_sentence=False):
    """Shorten by selecting whole previously cited sentences with the original source IDs."""
    from response_writer import scientific
    from types import SimpleNamespace
    if not previous.get('sources'):return
    candidates=[]
    anchors=set(re.findall(r'[a-z]{5,}',topic.lower()))-set('would should explain context previous question'.split())
    direct=set(re.findall(r'[a-z]{5,}',topic.split('\nPrevious')[0].lower()))-set('would should explain could matter change effect these those about does'.split())
    for para in previous['answer'].split('**Scientific references**')[0].splitlines():
        m=re.search(r'(\[\d+\](?:\s*\[\d+\])*)\s*$',para)
        if not m or para.startswith(('#','[','|','_','“')):continue
        for sentence in re.split(r'(?<=[.!?])\s+',para[:m.start()].strip()):
            if not 4<=len(sentence.split())<=43:continue
            if re.match(r'(?i)^(?:this|these|that|it|they|those|however|therefore|in contrast|the former|the latter)\b',sentence):continue
            tokens=set(re.findall('[a-z]{5,}',sentence.lower()))
            score=len(tokens&anchors)+4*len(tokens&direct)-len(sentence.split())*.08
            if re.search(r'\d',sentence) and not re.search(r'\d',topic):score-=3
            candidates.append((score,sentence+' '+m[1]))
    if not candidates:return
    best=max(range(len(candidates)),key=lambda i:candidates[i][0])
    lines=[candidates[best][1]]
    if not one_sentence and len(candidates)>1:
        other=next((line for i,(_,line) in enumerate(candidates) if i!=best and len(line.split())<28 and not re.search(r'\d',line.split('[')[0])),None)
        if other:lines.append(other)
    text,refs=scientific('\n\n'.join(lines),previous['sources'],SimpleNamespace(depth='direct'))
    if refs:return dict(query={'action':'analysis','science':topic},answer=text,sources=refs,result=[],calls=0,reused=True)
