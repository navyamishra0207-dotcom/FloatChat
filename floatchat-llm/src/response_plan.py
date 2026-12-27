"""V7 turn policy. A science prompt never becomes executable SQL."""
import re
from dataclasses import dataclass
from analytics import Plan, Task, NAMES
from evidence_plan import plan_evidence

@dataclass(frozen=True)
class ResponsePlan:
    intent: str
    depth: str
    topics: tuple
    table: bool
    graph: bool
    illustrative: bool = False

def style(q,plan,illustrative=False):
    evidence=plan_evidence(q)
    intent=('clarify' if plan.message else 'combined' if plan.tasks and plan.science else
            'science' if plan.science else 'comparison' if len(plan.tasks)>1 or
            any('region' in t.group_by for t in plan.tasks) else plan.tasks[0].kind)
    brief=bool(re.search(r'\b(?:only the answer|just the answer|one line|just the number|answer only)\b',q,re.I))
    return ResponsePlan(intent,'brief' if brief else evidence.mode,evidence.topics,
        bool(re.search(r'\btable\b',q,re.I)) or (intent in ('combined','comparison') and not brief),
        bool(re.search(r'\b(?:graph|chart|plot|visuali[sz]e)\b',q,re.I)),illustrative)

def related(q,history):
    """Resolve elliptical changes against a typed task, never against answer text."""
    if not history:return
    s=q.lower().strip(' ?.!')
    previous=history[-1]['plan']
    tasks=previous.get('tasks') or previous.get('anchor')
    if not tasks:return
    # Keep the selected observations available across explanatory follow-ups.
    if re.fullmatch(r'(?:why (?:is|was) (?:that|there (?:a |this |such a )?difference)|why|what (?:does|could) (?:this|that) mean|explain (?:this|that|the difference|the result)|(?:could|does|can) .{1,60} explain (?:this|it|that|the difference))',s):
        names=', '.join(dict.fromkeys(NAMES[v] for t in tasks for v in t['variables']))
        seas=', '.join(dict.fromkeys(r for t in tasks for r in t.get('regions',[]))) or 'Arabian Sea and Bay of Bengal'
        scope=' '.join(f'{t[k]} {u}' for t in tasks for k,u in [('depth','m'),('pressure','dbar')] if k in t)
        return Plan(science=(q+' Explain possible mechanisms affecting '+names+' in '+seas+' '+scope+
            '\nPrevious measurement for context only: '+names)[:1800])
    season=re.fullmatch(r'(?:(?:and|now|what about|how about|instead|same calculation) )*(?:(?:for|in|during) )?(?:the )?(southwest monsoon|summer monsoon|jja|djf|mam|son)',s)
    switch=re.fullmatch(r'(?:(?:and |now )?(?:what about |how about |instead use ))(?:the )?([a-z -]+?)(?: instead)?',s)
    if switch and len(tasks)==1 and tasks[0].get('kind','summary')=='summary':
        from planner import ALIASES,normalize
        from analytics import SURFACE,DIAGNOSTICS
        v=ALIASES.get(normalize(switch[1]))
        if v and v not in ('pressure','depth_m') and not tasks[0].get('year_from'):
            item=tasks[0]
            if v in SURFACE|DIAGNOSTICS and any(k in item for k in ['depth','pressure','conditions','cycle','platform']):
                return Plan(message='That variable cannot use the previous level or profile filters. Would you like its regional estimate?')
            if item.get('conditions') and v!=item['variables'][0]:
                return Plan(message='Which measurement conditions should I retain for the new variable?')
            if item.get('transform','none')=='none':
                return Plan(tasks=[Task(**{**item,'variables':[v]})])
    if season:
        months={'southwest monsoon':[6,7,8,9],'summer monsoon':[6,7,8,9],'jja':[6,7,8],
                'djf':[12,1,2],'mam':[3,4,5],'son':[9,10,11]}[season[1]]
        if any(t.get('start','2005-01-01')[4:]!='-01-01' or t.get('end','2025-12-31')[4:]!='-12-31' for t in tasks):
            return Plan(message='Which year should I use for the seasonal comparison?')
        return Plan(tasks=[Task(**{**t,'months':months}) for t in tasks])
    if re.fullmatch(r'(?:is|was|are|were) (?:this|that|it|the difference|those differences) (?:statistically )?significant',s):
        return Plan(tasks=tasks)

def attached_plan(q,history,original):
    """Add a surface example only to undated, unqualified two-basin physics questions."""
    if original.tasks or not original.science:return original,False
    s=q.lower()
    if not ('bay of bengal' in s and 'arabian sea' in s):return original,False
    if not re.search(r'\b(why|how|explain|mechanism|reason)\b',s):return original,False
    if re.search(r'\d|previous|earlier|without|only|brief|short|concise|no data|no numbers|monsoon|season|winter|summer|spring|autumn|depth|subsurface|deep|coast|bottom|trend|future|before|after|warming|cooling trend|near |during |offshore|equator|shelf|anomal|january|february|march|april|may |june|july|august|september|october|november|december',s):return original,False
    if re.search(r'\b(warm(?:er)?|cooler|colder|temperature|sst)\b',s):
        return Plan(tasks=[Task(variables=['oisst'],group_by=['region'],start='2019-01-01',end='2025-12-31')],science=original.science),True
    return original,False

def planning_input(q):
    if re.search(r'\b(why|explain|mechanism|define|how does|how do|describe)\b',q,re.I):return q
    return re.sub(r'^(?:show (?:me )?(?:a )?table of |give me only the answer for |just the answer for )|,?\s+(?:in a table|as a table|answer only|just the answer|only the answer|briefly)[.!?]*$','',q,flags=re.I).strip() or q

