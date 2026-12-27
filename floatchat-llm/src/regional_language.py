"""Closed grammar for like-for-like regional comparisons and their edits."""
import re
from analytics import Task, Plan, SURFACE, DIAGNOSTICS, NAMES
from planner import ALIASES, normalize, STATS
from dialogue_v8 import amend

FIELDS = {**ALIASES, **{v:v for v in NAMES}, 'upper ocean heat content':'heat100',
          'upper 100 m heat content':'heat100','backscatter':'bbp700',
          'oxygen saturation percentage':'oxygen_sat','percent oxygen saturation':'oxygen_sat',
          'sea surface temp':'sst','chl a':'chlorophyll','mixed-layer depth':'mld'}
METRICS = {**STATS, 'min':'minimum','max':'maximum','mean value':'mean','average value':'mean'}

def tokens(labels):
    return re.compile(r'(?<!\w)(?:'+'|'.join(map(re.escape,sorted(labels,key=len,reverse=True)))+r')(?!\w)')

FIELD = tokens(FIELDS)
METRIC = tokens(METRICS)
BASIN = re.compile(r'\b(?:arabian sea|bay of bengal)\b')
BOTH = re.compile(r'\b(?:both|two) (?:seas|regions|basins)\b')
LEVEL = re.compile(r'\bat (\d+(?:\.\d+)?) (m|dbar)\b')
INTERVAL = re.compile(r'\b(?:from )?(20\d\d)(?: to | *[–-] *)(20\d\d)\b')
YEAR = re.compile(r'\b(?:(?:in|during|for|to) )?(20\d\d)\b')
SEP = re.compile(r'\b(?:versus|vs|compared (?:with|to)|compare (?:with|to))\b\.?')
WORDS = re.compile(r'\b(?:a|the|me|please|can|you|compare|contrast|show|plot|graph|draw|chart|give|display|bar|make|create|what|is|was|how|does|do|differ|differs|difference|comparison|side by side|between|across|of|with|in|and|or|for|from|on|to)\b')

def changes(metric,levels,years,fields,interval=None):
    out={}
    if metric:out.update(statistic=metric,percentile=None)
    if levels:
        if set(fields)&(SURFACE|DIAGNOSTICS):
            return Plan(message="This surface or profile-wide measurement has no selectable sampling depth or pressure. Compare it without a level, or choose a depth-resolved variable.")
        value,unit=levels[0]
        if float(value)>2000:return Plan(message="Choose a level between 0 and 2,000 m or dbar.")
        out.update(depth=None,pressure=None)
        out['depth' if unit=='m' else 'pressure']=float(value)
    if interval:
        first,last=interval.groups()
        if years or not '2005'<=first<=last<='2025':
            return Plan(message="Use one ordered year range between 2005 and 2025. Selected 2026 data are available separately.")
        out.update(start=first+'-01-01',end=last+'-12-31')
    if years:
        year=years[0]
        if not '2005'<=year<='2026':return Plan(message='Which available year should I compare? The main archive ends in 2025, with selected Argo observations in 2026.')
        out.update(start=year+'-01-01',end=year+'-12-31')
    return out

def regional_pair(raw,window=10):
    """Consume every meaningful token. Unknown qualifiers stay with the full planner."""
    text=normalize(raw.replace('&',' and '))
    if 'bay of bengal' in text and 'arabian sea' not in text:
        text=re.sub(r'\bas\b(?= (?:vs|versus|and|or)\b)|(?<= in )as\b','arabian sea',text)
    text=re.sub(r'^which (?:(?:one|sea|region|basin) )?(?:has|had) (?:more|less|higher|lower) ','compare ',text)
    text=re.sub(r'\b(?:compared (?:with|to)|compare (?:with|to)) (?:that|those) in ', 'versus ', text)
    basins=BASIN.findall(text)
    if len(set(basins))!=2 and not (BOTH.search(text) and not basins):return
    if re.search(r'\b(?:why|explain|trend|by year|monthly average|relative difference|percentage difference)\b',text):return
    if not SEP.search(text) and not re.search(r'\b(?:compare|contrast|differ|differs|difference|comparison|side by side|graph|plot|chart)\b',text):return
    fields=FIELD.findall(text)
    if not fields:return
    keys=list(dict.fromkeys(FIELDS[f] for f in fields))
    # Protect numbers in registered labels (700 nm, upper 100 m, 10 m wind).
    rest=FIELD.sub(' ',text)
    levels=LEVEL.findall(rest)
    rest=LEVEL.sub(' ',rest)
    interval=INTERVAL.search(rest)
    if interval:rest=INTERVAL.sub(' ',rest,count=1)
    if re.search(r'\bfrom 20\d\d\b',rest):return
    years=YEAR.findall(rest)
    rest=YEAR.sub(' ',rest)
    metrics={METRICS[m] for m in METRIC.findall(rest)}
    rest=METRIC.sub(' ',rest)
    residue=WORDS.sub('',SEP.sub('',BOTH.sub('',BASIN.sub('',rest))))
    if re.sub(r'[\s,.:–—?]','',residue):return
    if len(set(levels))>1 or len(set(years))>1 or len(metrics)>1:
        return Plan(message="The two sides use different filters or statistics. Which common level, year and statistic should I use for a like-for-like comparison?")
    if len(keys)>1:
        # Only a list requested for both seas is a multi-variable comparison.
        if SEP.search(text) and basins:
            left,right=SEP.split(text,1)
            if all(FIELD.search(part) and BASIN.search(part) for part in (left,right)):
                return Plan(message="These are different measurements. Which one should I compare across both seas? You can also request both measurements for each sea.")
        if SEP.search(text) or not re.search(r'\b(?:compare|contrast|plot|graph|chart)\b',text):return
        if basins:
            matches=list(BASIN.finditer(text))
            variables=list(FIELD.finditer(text))
            if not (variables[0].start()>matches[-1].end() or variables[-1].end()<matches[0].start()):return
        if ' and ' not in text and ',' not in text:return
        if len(keys)>6:return
    if SEP.search(text):
        left,right=SEP.split(text,1)
        if BASIN.search(left) and BASIN.search(right):
            for pattern in (LEVEL,YEAR):
                if pattern.search(FIELD.sub('',left)) and not pattern.search(FIELD.sub('',right)):
                    return Plan(message="Does the filter on the first sea apply to both regions? Please put the shared year or level at the end.")
    kwargs=changes(next(iter(metrics),None),levels,years,keys,interval)
    if isinstance(kwargs,Plan):return kwargs
    try:return Plan(tasks=[Task(variables=[key],group_by=['region'],**kwargs) for key in keys])
    except ValueError:return

def regional_edit(raw,old):
    """Edit an existing two-region summary without losing its calendar or units."""
    if not old or old.get('group_by')!=['region'] or old.get('kind','summary')!='summary' or old.get('transform','none')!='none':return
    if old.get('conditions') or len(old['variables'])!=1:return
    s=normalize(raw)
    s=re.sub(r'^(?:(?:please|now|and|how about|what about|same comparison|same calculation|do the same|same for|repeat that|repeat|use|switch to|change to|compare|show|plot|graph|restrict it to|limit it to|for|the) )+','',s)
    s=re.sub(r' (?:instead|too|as well|please)$','',s)
    if s in ('all depths','at all depths','without the depth filter','remove the depth filter'):
        return amend(old,depth=None,pressure=None,tolerance=None)
    if s in ('all years','across all years','remove the year filter'):
        return amend(old,start=None,end=None)
    fields=FIELD.findall(s)
    rest=FIELD.sub(' ',s)
    levels=LEVEL.findall(rest)
    rest=LEVEL.sub(' ',rest)
    interval=INTERVAL.search(rest)
    if interval:rest=INTERVAL.sub(' ',rest,count=1)
    years=YEAR.findall(rest)
    rest=YEAR.sub(' ',rest)
    metrics=METRIC.findall(rest)
    if re.sub(r'[\s,]','',METRIC.sub('',rest)) or max(map(len,[fields,levels,years,metrics]))>1:return
    if not any([fields,levels,years,metrics,interval]):return
    if fields and s==fields[0] and raw==s and not levels and not years:return
    keys=[FIELDS[fields[0]]] if fields else old['variables']
    kw=changes(METRICS[metrics[0]] if metrics else None,levels,years,keys,interval)
    if isinstance(kw,Plan):return kw
    if fields:
        if keys[0] in SURFACE|DIAGNOSTICS and any(old.get(x) is not None for x in ('depth','pressure')):
            return Plan(message="This variable has no sampling level. Remove the depth filter before switching to it.")
        kw['variables']=keys
    if levels and old.get('depth' if levels[0][1]=='m' else 'pressure') is None:kw['tolerance']=None
    return amend(old,**kw)

