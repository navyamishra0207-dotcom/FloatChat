"""Local intent routing, amendment handling and conversation-aware scope checks."""
import re
from analytics import Plan,Task,BIO
from planner import local,normalize
from science_language import conceptual,CONTEXT
from dialogue_v8 import prior_task,amend

def route(q,history,window):
    raw=q.strip(' .!?').lower()
    norm=normalize(q)
    old=prior_task(history)
    if re.search(r'\b(?:in|during|for|from) (?:1[0-9]{3}|200[0-4])\b',raw) and re.search(r'\b(?:mean|average|median|maximum|minimum|compare)\b',raw):
        return Plan(message='This archive begins in 2005. Which available year should I use?')
    if not history and re.fullmatch(r'(?:and at \d+|compare (?:it|both)|same sea as before|what (?:was higher|about the previous month|was the difference)|how much at depth|show the other one)',raw):
        return Plan(message='Which measurement and region should I use? For a level, include metres or dbar.')
    if re.search(r'\b(?:mean|compare|show|median|average|maximum|minimum|find)\b',raw) and re.search(r'\b(?:mars|atlantic ocean|pacific ocean|southern ocean|red sea|baltic sea|mediterranean|arctic ocean)\b',raw):
        return Plan(message='The observation archive covers the Arabian Sea and Bay of Bengal. Which of those regions should I use?')
    if re.search(r'\b(?:phosphate|silicate|fish abundance|alkalinity|ammonium|carbon dioxide)\b',raw) and re.search(r'\b(?:mean|compare|show|median|average|maximum|minimum|find)\b',raw) and re.search(r'\d',raw):
        return Plan(message='That variable is absent from the local measurement archive. I can explain its oceanographic role or compare an available measurement instead.')
    if re.search(r'\b(?:forecast|predict)\b',raw) and re.search(r'\b20\d\d\b',raw):
        return Plan(message='The archive contains observations, so I can summarize past changes but cannot forecast a future measurement.')
    if old and re.fullmatch(r'(?:please )?(?:explain (?:the |this |that )?(?:graph|chart|plot)|what does (?:this|the) (?:graph|plot|chart) (?:show|mean))',raw):
        return Plan(tasks=[old])
    if old and re.fullmatch(r'(?:actually )?(?:i meant |use )?(pressure|depth)(?: instead of (?:depth|pressure))?',raw):
        dest='pressure' if 'pressure' in raw.split(' instead')[0] else 'depth'
        other='depth' if dest=='pressure' else 'pressure'
        if other in old:return amend(old,**{dest:old[other],other:None})
    if old and old.get('kind','summary')=='summary' and re.fullmatch(r'(?:now |and |what about |how about )?(?:in )?[a-z]+ 20\d\d',raw):
        from constraints_v9 import months
        if months(raw):return amend(old,start=raw[-4:]+'-01-01',end=raw[-4:]+'-12-31',months=months(raw))
    if not re.search(r'\d|our data|calculate|chart|plot|graph|how many|highest|lowest|\b(?:mean|median|average|statistics|count|range|annual|monthly)\b',raw):
        if re.match(r'^(?:what is (?!the (?:mean|median|average|maximum|minimum|difference|depth|temperature|salinity|oxygen))|explain the (?:relationship|connection)|how are .+ connected|does .+ (?:always|alone|prove|guarantee)|can .+ prove|is .+ always|is every |do all )',raw):
            return Plan(science=conceptual(q,history) or q[:1800])
        if history and history[-1]['plan'].get('science') and re.match(r'^(?:why|how so|go deeper|tell me more|can you elaborate|what about .+|what if .+|what evidence supports .+)$',raw):
            prev=history[-1]['plan']['science'].split(CONTEXT)
            if not re.search(r'\b(?:mean|median|temperature|salinity|oxygen)\b',raw) or not old:
                return Plan(science=(q[:400]+CONTEXT+' / '.join(dict.fromkeys([prev[0][:550],prev[-1][-550:]])))[:1800])
    # Separate the computation from the scientific clause without losing its subject.
    split=re.split(r'\s+and (?:explain|discuss|describe)\s+',q,flags=re.I,maxsplit=1)
    if len(split)==2 and re.search(r'\d',split[0]) and not re.search(r'\d|calculate|compare|plot|graph',split[1],re.I):
        p=local(split[0],history,window)
        if p and p.tasks and not p.science and not p.message:
            return Plan(tasks=p.tasks,science=q[:1800])
    if re.match('^(mean|median|average) ',raw):
        corrected=re.sub(r'\bmete?res?s?\b|\bmeteres\b','m',raw)
        from difflib import get_close_matches
        match=re.match(r'^(mean|average|median) ([a-z]{6,}) (?:in|at|for) ',corrected)
        if match:
            near=get_close_matches(match[2],['temperature','salinity','nitrate','chlorophyll','backscatter','oxygen'],n=2,cutoff=.82)
            if len(near)==1:corrected=corrected.replace(match[2],near[0],1)
        if corrected!=raw:
            p=local(corrected,history,window)
            if p and p.tasks:return p

def contextual(q,plan,history):
    if not plan.science or plan.tasks or not history:return plan
    anchor=history[-1]['plan'].get('tasks') or history[-1]['plan'].get('anchor')
    if anchor and re.search(r'\b(?:connect|support|compare|show)\b.*\b(?:observations|previous results|our data)\b',q,re.I):
        return Plan(tasks=anchor,science=plan.science)
    return plan
