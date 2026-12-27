"""Shared publication identity and conservative selection of complementary evidence."""
import re,json

def publication(url):
    u=url.lower().strip().rstrip('/')
    m=re.search(r'(?:doi\.org/|^)(10\.\d{4,9}/[^?#]+)',u)
    if m:return m[1]
    m=re.search(r'(\w+)\.copernicus\.org/articles/(\d+)/(\d+)/(\d{4})(?:/|$)',u)
    if m:return '10.5194/'+ '-'.join(m.groups())
    return u.split('#')[0]

def diversify(pool,topic,limit):
    """Greedy coverage with a penalty for same-paper repeats and overlapping windows."""
    from evidence_v10 import terms,frame,facets
    focus=terms(frame(topic))
    targets=[terms(c)&focus for c in facets(topic)]
    direct=bool(re.search(r'(?i)\b(why|how|drives?|mechanism|interaction)\b',topic))
    candidates={}
    for h in pool:
        if not h.get('url','').startswith('https://') or not h.get('text'):continue
        words=terms(h['text'])
        if not focus&words:continue
        mechanism=direct and bool(re.search(r'(?i)\b(?:because|through|results? in|reduces?|increases?|leads? to|driven|prevents?|limits?|enhances?)\b',h['text']))
        candidates.setdefault(h['text'],(h,words,publication(h['url']),float(mechanism)))
    selected=[]
    covered=set()
    # Preserve the leading relevant hit from hybrid retrieval before diversifying.
    if candidates and limit>0:
        seed=next(iter(candidates.values()))
        if len(seed[1]&focus)>=min(2,len(focus)):
            selected.append(seed)
            covered.update(seed[1])
            del candidates[seed[0]['text']]
    while candidates and len(selected)<limit:
        def score(item):
            h,w,key,m=item
            novelty=(w&focus)-covered
            return (len(w&focus)+1.6*len(novelty)+.65*sum(bool(x&novelty) for x in targets)
                    +.42*m+.45*bool(h.get('doi') or h['source'].startswith('research_papers/'))
                    -1.15*sum(k==key for _,_,k,_ in selected))
        item=max(candidates.values(),key=score)
        h,w,key,_=item
        del candidates[h['text']]
        if sum(k==key for _,_,k,_ in selected)>=2:continue
        if any(k==key and len(w&prior)>.82*len(w|prior) for _,prior,k,_ in selected):continue
        selected.append(item)
        covered.update(w)
    return [dict(h,evidence=[]) for h,_,_,_ in selected]

def fragile(o):
    audit=o.get('sensitivity',{})
    return audit.get('reversal') or any('ranking' in w for w in o.get('warnings',[]))

def comparison_scope(t,o,line):
    """Keep the measured estimates but avoid a conflicting basin-wide headline."""
    if not fragile(o) or not o.get('sensitivity',{}).get('common_months'):return line
    if t['group_by']!=['region'] or len(o['rows'])!=2 or t['statistic']!='mean':return line
    from assistant_engine import fmt,label
    method={'reading':'each reading','profile':'each profile','float':'each float','month':'each sampled month'}.get(t['weighting'])
    scope='With equal weight for '+method if method else 'With the selected spatial weighting'
    values=' and '.join(f"{fmt(r['mean'])} {o['unit']} in the {label(r,t)}" for r in o['rows'])
    return scope+', the sample means were '+values+'.'


# Concept features for retrieval only. They never add a factual statement to a reply.
FEATURES={
    'oxygen':r'oxygen|o2|hypoxi\w*|omz',
    'ventilation':r'ventilat\w*|circulation|advection|replenish\w*',
    'consumption':r'consum\w*|respir\w*|remineral\w*|utili[zs]ation',
    'salt':r'salin\w*|salt\w*|freshening|freshwater',
    'heat':r'temperature|warm\w*|cool\w*|heat\w*',
    'density':r'densit\w*|buoyan\w*',
    'nutrients':r'nutrient\w*|nitrate\w*|nitracline',
    'chlorophyll':r'chlorophyll|pigment\w*',
    'light':r'sunlight|daylight|light|noon|solar',
    'fluorescence':r'fluorescen\w*|quenching',
    'eddy':r'edd(?:y|ies)|mesoscale',
    'water movement':r'transport\w*|stirring|redistribut\w*|carr(?:y|ies)',
    'stratification':r'stratifi\w*|stability',
    'rain':r'rain\w*|precipitation|runoff|river\w*',
    'mixing':r'mix\w*|entrain\w*|turbulen\w*',
    'biomass':r'biomass|abundance',
    'biology':r'phytoplankton|bloom\w*|biological|primary production|productivity',
    'uptake':r'uptake|absorb\w*|take up',
    'pH':r'ph|acidif\w*|acidity',
    'carbon':r'carbon|co2|co₂|carbonate',
    'wind':r'wind\w*|monsoon\w*',
    'upwelling':r'upwell\w*',
    'limits':r'bias\w*|uncertaint\w*|quality|qc',
    'absence':r'missing|fill value',
    'independence':r'independen\w*|correlated|repeated',
    'sampling':r'sampl\w*|coverage|represent\w*|network|trajectory',
    'satellite':r'satellite\w*',
    'float':r'floats?|argo|profiling',
    'depth':r'depth\w*|vertical|subsurface',
    'signal':r'sensor\w*|optode\w*|instrument\w*',
    'inversion':r'inversion\w*',
    'solubility':r'solubility|soluble',
    'saturation':r'saturation|equilibrium',
    'cycle':r'surfacing|transmi\w*|asce\w*|drifting',
    'interannual variability':r'interannual|year to year',
    'pressure':r'pressure|dbar|decibar\w*',
    'front':r'fronts?|frontal',
    'radiation':r'solar|radiation|radiative',
    'convection':r'convection|convective|overturning',
    'mixing depth':r'thermocline|layer depth',
    'biological light':r'light limit\w*|sunlit|phytoplankton',
    'ocean colour':r'ocean colou?r|aerosols?',
    'sampling resolution':r'alias\w*|profile spacing|temporal resolution',
    'wind curl':r'(?:wind |stress )?curl|ekman pumping',
    'coastal breeze':r'(?:land|sea) breezes?',
    'remote forcing':r'remot(?:e|ely) forc\w*',
    'gas exchange':r'gas exchange|air[ –-]sea exchange|gas saturation',
    'seasonal reversal':r'monsoon revers\w*|seasonal revers\w*',
    'waves':r'waves?|rossby',
    'sea level':r'sea level|expansion',
    'energy storage':r'heat content|heat storage|store\w*|thickness\w*',
    'oxygen minimum':r'oxygen minimum|omz',
    'nutrient removal':r'denitrifi\w*',
    'wind stress':r'wind stress|ekman',
    'density compensation':r'compensat\w*|unchanged|opposing effects',
    'carbon export':r'export|sinking',
    'storm':r'storm\w*|cyclone\w*|typhoon\w*',
    'subduction':r'subduct\w*',
    'correlation':r'correlat\w*|association',
    'causation':r'caus\w*|prove|proof',
    'alkalinity':r'alkalinity|buffer\w*',
    'median':r'median',
    'maximum':r'maximum|largest',
    'scale':r'logarithm\w*|linear|scale',
    'physical gradient':r'gradient\w*|thermocline|halocline|pycnocline',
}
from functools import lru_cache
_patterns={k:re.compile(r'\b(?:'+v+r')\b',re.I) for k,v in FEATURES.items()}

@lru_cache(maxsize=1024)
def concepts(text):
    return frozenset(k for k,p in _patterns.items() if p.search(text))

def terms_overlap(q,body):
    from evidence_v10 import terms
    return bool((terms(q)-{'answer','provid','give','includ','reason','detail','limits','possib','scienc','relati','invest'})&terms(body))

def improve(topic,body,hits,brief):
    """Select reference notes only if they improve coverage. Never override conflicts or scope."""
    if '\nPrevious' in topic or 'disagree' in body or any(h.get('conflict') for h in hits):return body,hits
    if re.search(r'\b(?:year 20\d\d|atlantic|pacific|arctic|antarctic|fictional|mars|alien|forecast|future|predict)\b',topic,re.I):return body,hits
    if body.startswith(('Gemini could not','The sources appear')):return body,hits
    q=topic.split('\n')[0]
    if re.search(r'\b(?:bay of bengal|arabian sea|somali|oman)\b',q,re.I):return body,hits
    what=concepts(q)
    if 'missing' in q.lower() and re.search(r'(?i)\b(zero|record|absen\w*|value)\b',q):
        # Separate absence of a measurement from a numerical observation.
        what=frozenset({'absence'})
    # Match both requested endpoints before falling back to a word-level overlap.
    pair=re.match(r'(?i)^(?:what links|what connects|how are|what is the (?:relationship|connection) between|explain the interaction between) (.+?) and (.+?)(?:[?.!]|$)',q)
    if pair:
        from evidence_v10 import ROOT,terms
        endpoints=[terms(t) for t in pair.groups()]
        def fit(s):
            words=terms(s)
            ratios=[len(w&words)/max(len(w),1) for w in endpoints]
            return min(ratios),sum(ratios)
        glossary=json.loads((ROOT.parent/'v11_glossary.json').read_text(encoding='utf8'))
        rank,title,url,text=max((fit(text),title,url,text) for title,url,text in glossary)
        if rank[0]>=.5 and (not hits or rank>fit(body)):
            return text+' [1]',[dict(source='v11_notes/'+title+'-summary.txt',page=None,url=url,text=text,evidence=[text])]
    if not what and not re.match(r'(?i)^what is ',q) and hits and not re.search(r'\d',q) and not terms_overlap(q,body):
        return 'I could not verify a direct explanation in the available sources.',[]
    if not what or re.match(r'(?i)^what is (?:a |an |the )?[\w -]+[?.]*$',q):return body,hits
    from evidence_v10 import ROOT,references,terms
    from rag import INDEX
    if not INDEX.exists():return body,hits
    catalog=references(((ROOT/'concepts.json').stat().st_mtime_ns,(ROOT.parent/'v11_glossary.json').stat().st_mtime_ns),INDEX.stat().st_mtime_ns,(ROOT.parent/'v9_methods.json').stat().st_mtime_ns)
    def score(s):
        tags=concepts(s)
        shared=tags&what
        return len(shared)+.15*len(terms(q)&terms(s))-.09*len(tags-what),shared
    # Metadata describing a product cannot by itself explain a physical cause.
    if hits and re.search(r'(?i)\b(why|mechanism|drives?|affects?)\b',q) and not re.search(r'(?i)analysis|satellite|oisst|gridded|dataset',q):
        kept=[line for line in body.splitlines() if not re.search(r'(?i)optimum interpolation|grid estimate|data product',line)]
        if any(re.search(r'\[\d+\]',line) for line in kept):body='\n\n'.join(kept)
    best,current=score(body if hits else '')
    if hits and current==what and len(what)>1 and not re.search(r'(?i)optimum interpolation|sensor drift',body):return body,hits
    ranked=[]
    for h,_ in catalog:
        if not h['source'].startswith(('v11_notes/','v10_notes/','v9_methods/')):continue
        s=h['text']
        strength,overlap=score(s)
        if len(overlap)<min(2,len(what)):continue
        if len(what)==1 and not what&{'absence','independence','sampling','inversion','sea level','alkalinity','limits','salt','consumption'}:continue
        if len(what)==1 and not terms_overlap(q,s) and not what&{'salt','absence'}:continue
        if what=={'salt'} and not re.search(r'geograph|region|spatial',s):continue
        if len(overlap)*2<len(what):continue
        ranked.append((strength,h,overlap))
    if ranked:
        strength,h,matched=max(ranked,key=lambda a:a[0])
        if not hits or ('optimum interpolation' in body.lower() and 'oisst' not in q.lower() and matched==what) or (strength>best+.1 and len(matched)>len(current) and len(matched)>=len(what)-1):
            s=h['text']
            body,hits=s+' [1]',[dict(h,evidence=[s])]
            current=matched
    if not hits:return body,hits
    essential=what&{'gas exchange','remote forcing','wind curl','coastal breeze','seasonal reversal','waves','oxygen minimum','sea level','density compensation','wind stress','nutrient removal','interannual variability','absence','eddy','inversion'}
    if 'mixing depth' in what and 'float' in what and 'float' not in current:
        match=next((h for h,_ in catalog if {'mixing depth','float'}<=concepts(h['text']) and 'sample' in h['text'].lower()),None)
        if match:
            body,hits=match['text']+' [1]',[dict(match,evidence=[match['text']])]
            return body,hits
    if 'mixing depth' in what and 'oxygen sensor' in body.lower() and 'oxygen' not in what:
        return 'The available sensor evidence does not establish the cause of this layer-depth difference.',[]
    if not current and what and not terms_overlap(q,body):return 'I could not verify the requested link in the available sources.',[]
    if essential-current and not brief:
        return 'The sources I found do not establish the requested link involving '+', '.join(sorted(essential-current))+'.',[]
    if len(what)>=2 and len(current)==1 and not any(h.get('source','').startswith('research_papers/') for h in hits):
        return 'I found related material but could not verify the requested connection.',[]
    # A single vague term cannot substantiate a multi-process answer.
    if (len(what)>=3 and len(current)<2 or (what&{'absence','independence'})-current) and not re.search(r'\b(?:independent evidence|independent of)\b',q,re.I):
        return 'I could not verify the requested connection in the research library.',[]
    return body,hits

def retrieval_question(q):
    """Exclude generic writing requests from evidence queries while keeping intent."""
    direct,sep,context=q.partition('\nPrevious')
    lead=re.split(r'(?i)(?<=[?.!])\s+(?=(?:give|include|mention|discuss|explain|list|provide)\s+(?:(?:a|one|the|two|some)\s+)?(?:limitation|caveat|exception|reason|counterexample|uncertaint|reference|citation))',direct,maxsplit=1)
    if len(lead)>1 and not concepts(lead[1]) and not re.search(r'\d',lead[1]):
        direct=lead[0].rstrip(' .?')+'. What limits this explanation?'
    return direct+sep+context

def planner_message(q):
    """Never expose the planner's unverified prose as scientific evidence."""
    if re.match(r'(?i)^(?:can|could|do|does|is|are|explain|why|define|describe|how|what (?:is|are|does))\b',q) and not re.search(r'(?i)\b(?:mean|average|median|count|maximum|minimum|compare|calculate|our data|how many)\b',q):
        from analytics import Plan
        return Plan(science=q[:1800])
    from analytics import Plan
    return Plan(message='I could not resolve those filters. Which measurement, region and time period should I use?')
