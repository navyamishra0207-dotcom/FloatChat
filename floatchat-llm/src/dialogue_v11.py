"""Resolve compact measurement scopes and historical requests without generative SQL."""
import re
from analytics import Plan,Task,Test,BIO
from planner import ALIASES,normalize,local
from dialogue_v8 import amend,prior_task

UNDO=re.compile(r'(?:please )?(?:undo(?: (?:the |my )?(?:last )?(?:change|edit|step|filter))?|go back one step|revert (?:the )?last change)')
def recall(raw,history):
    undo=UNDO.fullmatch(raw)
    back=re.fullmatch(r'(?:go back to|return to|repeat|restore|show|use) (?:the |my )?(original|first|second|third|previous|earlier) (comparison|analysis|calculation|result|query|depth)(?: again)?',raw)
    if not (undo or back):return
    states=[]
    for turn in history:
        tasks=turn['plan'].get('tasks')
        if not tasks:continue
        if back and back[2]=='comparison' and not (len(tasks)>1 or any('region' in t.get('group_by',[]) for t in tasks)):continue
        if UNDO.fullmatch(turn['question'].lower().strip(' ?.!!')) and len(states)>1 and tasks==states[-2]:
            states.pop()
        elif not states or tasks!=states[-1]:states.append(tasks)
    index=-2 if undo else {'original':0,'first':0,'second':1,'third':2,'previous':-2,'earlier':-2}[back[1]]
    try:tasks=states[index]
    except IndexError:return Plan(message='I don’t have that earlier calculation in this chat. Which measurement and filters should I restore?')
    if back and back[2]=='depth':
        old=prior_task(history)
        if old and len(tasks)==1 and 'depth' in tasks[0]:
            return amend(old,pressure=None,depth=tasks[0]['depth'],tolerance=tasks[0].get('tolerance'))
        return Plan(message='Which depth in metres should I use?')
    return Plan(tasks=tasks)

from regional_language import regional_pair, regional_edit

def route(question,history,window):
    raw=question.strip(' !?.').lower()
    pair=regional_pair(raw,window) if re.search(r'(?i)arabian|bengal|bob|both|two|basins',raw) else None
    if pair:return pair
    previous=recall(raw,history)
    if previous:return previous
    old=prior_task(history)
    if history and not old:
        tasks=history[-1]['plan'].get('tasks',[])
        # A shared edit can be replayed only across like-scoped variables.
        if len(tasks)>1 and all({k:v for k,v in t.items() if k!='variables'}==
                                {k:v for k,v in tasks[0].items() if k!='variables'} for t in tasks):
            edits=[regional_edit(raw,t) for t in tasks]
            if all(edits):
                problem=next((e for e in edits if e.message),None)
                if problem:return problem
                unique={e.tasks[0].model_dump_json():e.tasks[0] for e in edits}
                return Plan(tasks=list(unique.values()))
    if not history and re.fullmatch(r'(?:how much|calculate it|that value.*|same time.*|which was warmer|at \d+|compare (?:them|at \d+)|the other region|and deeper|what about it|can i see it|what did you use|what is higher|show those two|give me the figures|use the earlier one|how reliable is that|repeat the result|switch the scope|why there|which year was that|how many observations there|plot the first one)',raw):
        return Plan(message='Which measurement and region should I use? Include the depth or pressure if you have one in mind.')
    if old:
        edit=regional_edit(raw,old)
        if edit:return edit
        level=re.fullmatch(r'(?:(?:repeat|now|and|same|instead|what about|how about|at|for|use|this|that)\s+)+(\d+(?:\.\d+)?)\s*(m|metres?|meters?|dbar|decibars?)',raw)
        if level and old.get('kind','summary')=='summary' and not old.get('conditions'):
            name='depth' if level[2].startswith('m') else 'pressure'
            changes={'depth':None,'pressure':None,name:float(level[1])}
            if name not in old:changes['tolerance']=None
            return amend(old,**changes)
        year=re.fullmatch(r'(?:restrict|limit|narrow) (?:it|this|that|these results) to (20\d\d)',raw)
        if year:return amend(old,start=year[1]+'-01-01',end=year[1]+'-12-31')
    # Use bounded full matches to avoid dropping extra conditions or dates.
    if re.match(r'^(?:contrast|compare)\b',raw):
        scoped=re.sub(r'^(?:contrast|compare)\s+','compare ',raw)
        scoped=re.sub(r'\b(?:between|across|in) (?:the )?(?:two|both) (?:basins|seas|regions)\b','in both seas',scoped)
        if scoped!=raw and re.fullmatch(r'compare [a-z -]+ in both seas at \d+(?:\.\d+)?\s*(?:m|meters?|metres?|dbar)',scoped):
            from dialogue_v8 import interpretation
            return interpretation(scoped,[],window) or local(scoped,[],window)
    if re.match(r'^where (?:is|are|does)\b',raw) and 'between' in raw and not re.search(r'latitude|longitude|map|location|station|coordinate',raw):
        p=local(re.sub('^where ','at what depths ',raw),[],window)
        if p and len(p.tasks)==1 and p.tasks[0].kind=='inverse':return p
    inverse=re.fullmatch(r'(?:at )?(?:which|what) (pressure|depth) (?:is|was|does) ([a-z -]+?) (?:approximately |about |around |near |equal to )?(-?\d+(?:\.\d+)?)(?: in (?:the )?(arabian sea|bay of bengal|both seas))?(?: in (20\d\d))?',raw)
    if inverse:
        from range_parser import ALIASES as fields
        v=fields.get(normalize(inverse[2]))
        if v in BIO|{'temperature','salinity'}:
            basin={'arabian sea':['Arabian Sea'],'bay of bengal':['Bay of Bengal']}.get(inverse[4],[])
            year=inverse[5]
            if year and not '2005'<=year<='2025':return
            dates=dict(start=year+'-01-01',end=year+'-12-31') if year else {}
            return Plan(tasks=[Task(variables=[v],kind='inverse',regions=basin,target=float(inverse[3]),output='pressure' if inverse[1]=='pressure' else 'depth_m',statistic='median',**dates)])
    request=re.search(r'\b(?:mean|median|average|compare|show|minimum|maximum|calculate|plot|at \d+)\b',raw)
    if request and re.search(r'\b(?:iron|phosphate|silicate|ammonium|alkalinity|fish abundance|zinc|methane)\b',raw) and not re.search(r'\b(?:explain|why|how|discuss)\b',raw):
        return Plan(message='That measurement is missing from the local archive. I can discuss the science or check another measured variable.')
    if request and re.search(r'\b(?:caribbean|bering|black|north|south china|red|baltic|mediterranean|caspian) sea\b',raw):
        return Plan(message='The regional data cover the Arabian Sea and Bay of Bengal. Which would you like to use?')
    if re.match(r'^(?:can|do|does|could)\b.*\bsatellites?\b',raw) and re.search(r'\b(?:directly|measure|observe)\b',raw) and not re.search(r'\b(?:our|my|compare|show|mean|median)\b',raw):
        return Plan(science=question[:1800])
    if re.match(r'^(?:does|do|can|is|are)\b',raw) and re.search(r'\b(?:sensor|solar|radiation|salinity|chlorophyll|oxygen|density|satellites|warming|temperature)\b',raw) and not re.search(r'\d|\b(?:there|my|our|it|this|these|those|graph|chart|show|give|you|calculate|compare|mean|median|result|data|higher|lower|warmer|colder)\b',raw):
        return Plan(science=question[:1800])
    definition=re.fullmatch(r'(?:(?:in plain english|briefly|in simple terms)[, ]+)?(?:what is|(?:can|could) you define|define|what do (?:you|scientists) mean by|what does) (.+?)(?: mean)?',raw)
    if definition and re.fullmatch(r'(?:a |the )?(?:deep chlorophyll maximum|ocean heat content|oxygen minimum zone|oxygen saturation|conservative temperature)',definition[1]):
        return Plan(science='What is '+definition[1]+'?')
    if definition and not re.search(r'\d|\b(?:mean|median|maximum|minimum|average|highest|lowest|difference|between|there|this|that|it|at|in|our|your|previous|chart|graph|value|result|data|range|by|of the)\b',definition[1]) and not raw.startswith('what is '):
        return Plan(science='What is '+definition[1]+'?')
    if re.match(r'^(?:can|does|do|is|are|could|why|how|what)\b',raw) and re.search(r'\b(?:prove|always|only|alone|impossible|guarantee|ever|everywhere|missing|linear|interpreted|independent|feed|sensor errors|satellites|represent|representative|bias|qc flag)\b',raw) and not re.search(r'\b(?:that|it|this|these|those|compare|our|your|my|plot|graph|calculate|average|show|give|list|count|how many|which|how much)\b',raw) and not re.search(r'\d+\s*(?:m|dbar)\b',raw):
        return Plan(science=question[:1800])
    if not re.search(r'\d|\b(?:graph|chart|plot|our|this|that|previous|those|these|it|compare|calculate|mean|median|observed|data|higher|lower)\b',raw) and re.match(r'^(?:what evidence links|how would you investigate|how might|what links|what drives|what controls|what are the limits|explain the interaction|why might|why would|why can|how can|how does|how do|is (?:a|every|the|an)|does every|do all|are all)\b',raw):
        return Plan(science=question[:1800])
    # Handle reordered requests only when every clause is accounted for.
    short=re.fullmatch(r'(arabian sea|bay of bengal),?\s+(\d+(?:\.\d+)?)\s*(m|dbar)\s*[,–—-]\s*(mean|median|minimum|maximum|average) ([a-z -]+)',raw)
    if short:
        return local(f'{short[4]} {short[5]} in {short[1]} at {short[2]} {short[3]}',[],window)
    condition=re.fullmatch(r'(.+?)\s+(?:where|when|provided that|with)\s+([a-z -]+?) (?:is )?between (-?\d+(?:\.\d+)?) and (-?\d+(?:\.\d+)?)',raw)
    if condition:
        v=ALIASES.get(normalize(condition[2]))
        if v in BIO|{'temperature','salinity'}:
            lo,hi=map(float,condition.group(3,4))
            if lo>hi:return Plan(message='The lower limit exceeds the upper limit. Which range did you intend?')
            p=local(condition[1],history,window)
            if p and len(p.tasks)==1 and p.tasks[0].kind=='summary' and not p.science:
                task=p.tasks[0]
                filters=[Test(variable=v,op=op,value=value) for op,value in [('>=',lo),('<=',hi)]]
                return amend(task.model_dump(exclude_none=True),conditions=task.conditions+filters)

