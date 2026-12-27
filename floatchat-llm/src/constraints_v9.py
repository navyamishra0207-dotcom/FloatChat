"""Check explicit scope independently of the planner. Use typed amendments for short replies."""
import calendar,re
from analytics import Plan,Task,BIO
from planner import ALIASES,normalize

def months(q):
    return [i for i in range(1,13) if re.search(r'\b(?:'+calendar.month_name[i]+'|'+calendar.month_abbr[i]+r')\b',q,re.I)]

def intercept(q,old,window):
    from dialogue_v8 import amend
    raw=q.lower().strip(' ?!.')
    s=normalize(q)
    if re.match(r'^(?:how (?:might|would|could)|can changing|why (?:might|can))\b',raw) and re.search(r'\b(?:monsoon|winds?|mixing|oxygen|evaporation|runoff|salinity|stratification|seawater)\b',raw) and not re.search(r'\d|our data|calculate|compare|plot|graph|how many|that|this|these',raw):
        return Plan(science=q[:1800])
    if old:
        if re.fullmatch(r'(?:do not|don.t|dont) (?:use|restrict to) (?:shared|common) months',raw):
            return amend(old,common=False)
        if re.fullmatch(r'(?:and |what about |how about |now |in |for |the )*(?:previous|following|next) year',raw) and old.get('start') and old.get('end') and old['start'][:4]==old['end'][:4]:
            s=str(int(old['start'][:4])+(-1 if 'previous' in raw else 1))
        change=re.fullmatch(r'(?:(?:what about|how about|now|and|in|for|use|same for|instead) )*(20\d\d|[a-z]+)(?: instead)?',s)
        if change:
            val=change[1]
            if val.isdigit() and 2005<=int(val)<=2026:
                return amend(old,start=val+(old.get('start') or '2000-01-01')[4:],end=val+(old.get('end') or '2000-12-31')[4:])
            if months(val):return amend(old,months=months(val))
        if old.get('start','').startswith('2026') and old.get('kind','summary')=='summary':
            var=re.fullmatch(r'(?:what about|how about|and|now|same for) (.+?)(?: instead)?',s)
            if var and var[1] in ALIASES:
                return amend(old,variables=[ALIASES[var[1]]])
    group=re.search(r'\bby (month|float|year)s?$',raw)
    if group and not re.search(r'weight|average by',raw):
        from planner import local
        key={'month':'month','float':'platform','year':'year'}[group[1]]
        base=raw[:group.start()].strip(' ,')
        if old and base in ('','now','compare','and','show it','break it down','split it','group it'):task=old
        else:
            p=local(base,[],window) if base else None
            task=p.tasks[0].model_dump(exclude_none=True) if p and len(p.tasks)==1 and not p.science else None
        if task and task.get('kind','summary')=='summary':
            return amend(task,group_by=[g for g in task.get('group_by',[]) if g=='region']+[key])
    if re.fullmatch(r'(?:pearson )?correlation between .+',s):
        fields=list(dict.fromkeys(v for k,v in ALIASES.items() if v in BIO|{'temperature','salinity'} and re.search(r'\b'+re.escape(k)+r'\b',s)))
        regions=[r for r in ('Arabian Sea','Bay of Bengal') if r.lower() in s]
        levels=re.findall(r'(\d+(?:\.\d+)?)\s*(m|dbar)\b',s)
        if len(fields)==2 and len(regions)==1 and len(levels)<=1 and not months(raw) and not re.search(r'\b(?:20\d\d|season|by|during|from|below|above|lag|winter|summer|only|excluding)\b',s):
            level={('depth' if levels[0][1]=='m' else 'pressure'):float(levels[0][0])} if levels else {}
            return Plan(tasks=[Task(kind='correlation',variables=fields,regions=regions,**level)])

def validate(q,plan):
    if not plan.tasks:return plan
    s=normalize(q)
    raw=q.lower()
    if re.search(r'\b(night|nighttime|daytime|midnight|noon|dawn|dusk|sunrise|sunset)\b',raw):
        return Plan(message='I cannot filter by time of day. Would you like all eligible times instead?')
    if len(plan.tasks)!=1:return plan
    t=plan.tasks[0]
    mismatch=[]
    mm=months(raw)
    if len(mm)==1 and mm!=t.months and not (t.start and t.end and int(t.start[5:7])==int(t.end[5:7])==mm[0]):
        mismatch.append('calendar month')
    years=set(re.findall(r'\b20\d\d\b',s))
    if len(years)==1 and not any(d and d[:4] in years for d in [t.start,t.end]) and not re.search(r'20\d\d\s*(?:m|dbar)\b',s):mismatch.append('year')
    levels=re.findall(r'(\d+(?:\.\d+)?)\s*(m|dbar)\b',s)
    if len(levels)==1 and t.kind in ('summary','correlation') and not t.conditions and not re.search(r'\b(?:above|below|within|between|upper|top|from|to|deeper|shallower|tolerance|gap|under|over)\b|±',s):
        n,u=levels[0]
        if (t.depth if u=='m' else t.pressure)!=float(n) and not set(t.variables)&{'heat100','wind','wind_u','wind_v'}:mismatch.append('vertical coordinate')
    if 'by month' in raw and 'weight' not in raw and not set(t.group_by)&{'calendar_month','month'}:mismatch.append('monthly grouping')
    if t.crossing and (len(mm)>1 or re.search(r'\b(?:percentile|minimum|maximum|excluding|by|near|every|before|after)\b',raw)):mismatch.append('crossing selection')
    if mismatch:return Plan(message='I could not apply the requested '+', '.join(mismatch)+'. Please give one region or both seas, one time window and an optional level with units.')
    return plan
