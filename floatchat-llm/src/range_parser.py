"""Local inclusive intervals. Preserve the measurement unit and vertical coordinate separately."""
import calendar,re,math
from analytics import SURFACE,Task,Plan,DIAGNOSTICS,NAMES,UNITS

ALIASES={'rainfall':'rain','rain':'rain','wind speed':'wind','daily sst':'oisst','oisst':'oisst',**{name.lower():v for v,name in NAMES.items()},
    'oxygen':'doxy','doxy':'doxy','dissolved o2':'doxy','o2':'doxy',
    'oxygen saturation percentage':'oxygen_sat','o2 saturation':'oxygen_sat',
    'chlorophyll':'chlorophyll','chlorophyll a':'chlorophyll','chl-a':'chlorophyll',
    'temp':'temperature','ct':'ct','sigma0':'sigma0','sigma 0':'sigma0','sigma-0':'sigma0',
    'potential density anomaly':'sigma0','density anomaly':'sigma0','aou':'aou',
    'apparent oxygen utilisation':'aou','backscatter':'bbp700','particle backscatter':'bbp700',
    'bbp700':'bbp700','bbp':'bbp700','mld':'mld','heat content':'heat100',
    'upper 100 m heat content':'heat100','sst':'sst','sea surface temperature':'sst','noaa sst':'sst',
    'thermocline':'thermocline','halocline':'halocline','pycnocline':'pycnocline'}
for coord in ('depth','pressure'):ALIASES.pop(coord)

PARAM=r'(?<!\w)(?:'+'|'.join(map(re.escape,sorted(ALIASES,key=len,reverse=True)))+r')(?!\w)'
NUM=r'[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:e[+-]?\d+)?'
UNITS_RE={'°C':r'degrees?(?:\s*(?:celsius|c))?|°\s*c|celsius|c','PSU':'psu',
 'µmol/kg':r'(?:[uµμ]mol|micromoles?)\s*(?:/|per|\s)\s*kg(?:\^?[-⁻][1¹])?',
 'mg/m³':r'mg\s*(?:/\s*m\^?[3³]|m\^?[-⁻][3³])','kg/m³':r'kg\s*(?:/\s*m\^?[3³]|m\^?[-⁻][3³])',
 'GJ/m²':r'gj/m\^?[2²]','m⁻¹':r'm\^?[-⁻][1¹]|1/m','%':r'%|percent',
 'dbar':'dbars?|decibars?','m':'meters?|metres?|m','unsupported':r'mg/l|ml/l|°?f|fahrenheit|ppm|ppt|°k|kelvin|[uµμ]mol/l'}
UNIT='(?:'+'|'.join(UNITS_RE.values())+r')(?![a-z/])'
INTERVAL=re.compile(r'(?<![\w.])('+NUM+r')\s*('+UNIT+r')?\s*(?:[-–—]|\bto\b|\band\b)\s*('+NUM+r')\s*('+UNIT+r')?(?![\d.])')
def parse_range(s,history):
    s=s.replace('where in the water column','at what depths')
    s=re.sub(r'\b(?:how deep|what depth range)\b','at what depth',s)
    s=re.sub(r'\b(?:a )?depth of\b','depth',s)
    s=re.sub(r'\b(?:do|d\.o\.) (?=(?:levels? |is |between |from |concentration))','doxy ',s)
    count_unit=next((key for phrase,key in [('floats','floats'),('profiles','profiles'),('months','months_observed')] if re.search(r'\b'+phrase+r'\b',s)),None)
    count_requested=bool(re.search(r'\bhow many\b|\bcount\b',s))
    if re.search(r'\b(?:strictly|excluding|exclusive|except|not|outside|without)\b',s):return
    s=re.sub(r'\b(?:show|give) (?:me )?the same (?:thing )?', 'same ',s)
    if not re.search(r'\d',s):s=re.sub(r'\b(?:in |use )?dbar instead\b','pressure instead',s)
    if not re.search(r'\d',s):s=re.sub(r'\b(?:in |use )?m instead\b','depth instead',s)
    prior=history[-1]['plan'].get('tasks',[]) if history else []
    old=prior[0] if len(prior)==1 and prior[0].get('bounds') else None
    s=s.replace('temperatures','temperature').replace('salinities','salinity')
    s=re.sub(r'\b(?:bob|bay of bengal)\b','bay of bengal',s)
    # Keep year spans separate from measurement intervals.
    dates=re.search(r'\b(?:from |between )?((?:19|20)\d\d)\s*(?:to|[-–—])\s*((?:19|20)\d\d)\b(?!\s*(?:m|dbar)\b)',s)
    if dates and len(list(INTERVAL.finditer(s)))>1:
        if not '2005'<=dates[1]<=dates[2]<='2025':return Plan(message='Choose a chronological period within 2005–2025.')
        result=parse_range(s[:dates.start()]+' '+s[dates.end():],history)
        if result:
            for task in result.tasks:task.start,task.end=dates[1]+'-01-01',dates[2]+'-12-31'
        return result
    # A second measurement range narrows the same samples, not a separate series.
    matches=list(INTERVAL.finditer(s))
    if any(not math.isfinite(float(m[i])) for m in matches for i in (1,3)):
        return Plan(message='Please enter finite lower and upper limits.')
    if len(matches)==2 and re.search(r'\b(?:while|and|with)\b',s[matches[0].end():matches[1].start()]):
        second=matches[1]
        clause=s[matches[0].end():second.start()]
        name=re.fullmatch(r'\s*(?:while|and|with)\s+(?:the )?('+PARAM+r')\s+(?:(?:is|was|between|from)\s+)*',clause)
        if not name:return
        extra=ALIASES[name[1]]
        if extra in DIAGNOSTICS or extra in SURFACE:return
        first=parse_range(s[:matches[0].end()]+' '+s[second.end():],history)
        if not first or not first.tasks or first.tasks[0].kind!='inverse':return
        lo,u,hi,w=second.groups()
        if float(lo)>=float(hi):return Plan(message='Enter a lower value followed by a higher one.')
        if any(x and not re.fullmatch(UNITS_RE.get(UNITS[extra],r'(?!)'),x) for x in (u,w)):
            return Plan(message=f'Check the unit for {NAMES[extra]}.')
        task=first.tasks[0].model_dump()
        task['conditions'].extend(dict(variable=extra,op=op,value=float(x)) for op,x in [('>=',lo),('<=',hi)])
        return Plan(tasks=[Task(**task)])
    match=matches[0] if matches else None
    if not match and not old:return
    units=set()
    if match:
        a,u,b,w=match.groups()
        low,high=float(a),float(b)
        if 1900<=low<=2100 and 1900<=high<=2100 and not (u or w):return
        units={k for x in (u,w) if x for k,pat in UNITS_RE.items() if re.fullmatch(pat,x)}
        s=s[:match.start()]+' '+s[match.end():]
    if match and not old and len(prior)==1 and not re.search(PARAM,s):
        # Replace a previous pair of vertical limits without retaining the old band.
        task=prior[0].copy()
        conditions=task.get('conditions',[])
        if (re.fullmatch(r'(?:\s|now|use|instead|between|and|from|what about|how about|change|to|the|range|repeat|at)+',s)
            and len(conditions)==2 and task.get('kind','summary')=='summary'
            and {c['op'] for c in conditions}=={'>=','<='} and conditions[0]['variable']==conditions[1]['variable']):
            coord=conditions[0]['variable']
            if units in ({'m'},{'dbar'}) and coord in ('depth_m','pressure'):coord='depth_m' if 'm' in units else 'pressure'
            if units and units!={UNITS[coord]}:return Plan(message=f'Check the unit for {NAMES[coord]}.')
            if low>=high or (low<0 and coord in ('depth_m','pressure')):return Plan(message='Check the lower and upper limits.')
            task['conditions']=[dict(variable=coord,op=op,value=x) for op,x in [('>=',low),('<=',high)]]
            return Plan(tasks=[Task(**task)])
    names=re.findall(PARAM,s)
    if len(names)>1:return
    s=re.sub(PARAM,' ',s)
    axes=re.findall(r'\b(depth|pressure)s?\b',s)
    if len(set(axes))>1:
        if names or len(axes)!=2:return
        if axes==['depth','pressure'] and units=={'dbar'}:axes=['depth']
        elif axes==['pressure','depth'] and units=={'m'}:axes=['pressure']
        else:return
    axis=axes[0] if axes else None
    follow=bool(old and (not names or re.match(r'^(?:and|now|what about|how about|instead|same|change|switch)\b',s)))
    if not names and not follow:
        if axis and units in ({'m'},{'dbar'}) and (axis=='depth')!=('m' in units):
            names=['vertical coordinate']
        else:return
    v=('pressure' if 'dbar' in units else 'depth_m') if names==['vertical coordinate'] else ALIASES[names[0]] if names else old['variables'][0]
    if not match:
        if not axis and not re.search(r'\d|arabian sea|bay of bengal|both|other sea|how many|same|instead|january|february|march|april|may|june|july|august|september|october|november|december',s):return
        if not follow:return
        if names and old['variables']!=[v]:
            return Plan(message=f'Which range should I use for {NAMES[v]} ({UNITS[v] or "unitless"})?')
        low,high=old['bounds']
    if follow and not axis and not (match and units in ({'m'},{'dbar'})):axis='depth' if old.get('output','depth_m')=='depth_m' else 'pressure'
    regions=[r for r in ['Arabian Sea','Bay of Bengal'] if r.lower() in s]
    if 'both' in s:regions=[]
    elif not regions and follow:
        regions=old.get('regions',[])
        if 'other sea' in s and len(regions)==1:regions=['Arabian Sea' if regions[0]=='Bay of Bengal' else 'Bay of Bengal']
    years=re.findall(r'\b(?:19|20)\d\d\b',s)
    if len(years)>1:return
    if years and not 2005<=int(years[0])<=2025:return Plan(message='Available years are 2005–2025.')
    opts={k:old[k] for k in ('start','end','months','conditions','platform','cycle') if follow and k in old}
    if years:opts.update(start=years[0]+'-01-01',end=years[0]+'-12-31')
    months=[i for i,m in enumerate(calendar.month_name) if i and re.search(r'\b'+m.lower()+r'\b',s)]
    if months:opts['months']=months
    s=re.sub(r'\b(?:'+ '|'.join(m.lower() for m in calendar.month_name if m)+r'|(?:19|20)\d\d)\b',' ',s)
    s=re.sub(r'\b(?:bay of bengal|arabian sea|other sea|both|seas|regions|basins|same|calculation|change|switch|compare|repeat|again|range|interval|depths?|pressures?|dbar|instead|now|about|how|many|readings|observations|measurements|profiles|distinct|different|floats|measured|months|had|reaches|reach|concentrations?|levels?|values?|what|which|where|when|does|occur|are|were|lies?|falls?|found|water|have|has|having|is|was|can|you|we|i|show|give|me|find|please|the|a|in|of|for|with|at|to|between|from|and|during|only|just|that|it|there|use|plot|graph)\b',' ',s)
    stats=re.findall(r'\b(mean|average|median|minimum|maximum|count)\b',s)
    if len(stats)>1:return
    if re.sub(r'\b(mean|average|median|minimum|maximum|count)\b|[\s,?:]','',s):return
    if low>=high:return Plan(message='Enter a lower value followed by a higher one.')
    stat='mean' if stats==['average'] else stats[0] if stats else 'count'
    if count_requested and count_unit:
        if v in SURFACE and count_unit in ('floats','profiles'):return Plan(message='NOAA SST has monthly estimates and no float or profile identifiers.')
        stat=count_unit
    if match and 'conditions' in opts and units in ({'m'},{'dbar'}):return
    kw=dict(variables=[v],regions=regions,**opts)
    if units in ({'m'},{'dbar'}) and v not in DIAGNOSTICS and v not in ('pressure','depth_m') and (not axis or stats):
        if v in SURFACE:return Plan(message='NOAA SST is a monthly surface product without depth levels.')
        if low<0:return Plan(message='Depth and pressure must be nonnegative.')
        coord='depth_m' if 'm' in units else 'pressure'
        return Plan(tasks=[Task(**kw,statistic=stat if stats or count_requested else 'mean',group_by=[] if len(regions)==1 else ['region'],
            conditions=[dict(variable=coord,op=op,value=x) for op,x in [('>=',low),('<=',high)]])])
    if v in ('pressure','depth_m') and low<0:return Plan(message='Depth and pressure must be nonnegative.')
    if units and units!={UNITS[v]}:
        return Plan(message=f'Please express the {NAMES[v]} range in {UNITS[v] or "unitless pH values"}. I cannot assume a unit conversion.')
    if v in DIAGNOSTICS or v in SURFACE:
        if axis:return Plan(message=f'{NAMES[v]} is a '+('monthly surface estimate' if v in SURFACE else 'profile-level estimate')+'. Ask how many estimates fall within that range.')
    elif axis:
        if count_requested and count_unit:
            conditions=kw.pop('conditions',[])
            limits=[dict(variable=v,op=op,value=x) for op,x in [('>=',low),('<=',high)]]
            return Plan(tasks=[Task(**kw,conditions=conditions+limits,statistic=stat,group_by=[] if len(regions)==1 else ['region'])])
        return Plan(tasks=[Task(**kw,kind='inverse',statistic=stat if stats else 'median',bounds=(low,high),output='pressure' if axis=='pressure' else 'depth_m')])
    elif not stats and not count_requested:
        return
    return Plan(tasks=[Task(**kw,statistic=stat,group_by=[] if len(regions)==1 else ['region'],
        conditions=[dict(variable=v,op=op,value=x) for op,x in [('>=',low),('<=',high)]])])

