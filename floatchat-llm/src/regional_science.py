"""Select linked mechanism evidence for regional comparisons, independent of the numeric planner."""
from dataclasses import dataclass,replace
from functools import lru_cache
from pathlib import Path
import json,hashlib
import re
from analytics import NAMES,Plan,SURFACE,DIAGNOSTICS
from planner import normalize
from regional_language import FIELD,FIELDS,BASIN,BOTH,LEVEL,regional_pair
from response_writer import scientific

LIBRARY=Path(__file__).resolve().parents[1]/'knowledge_base'/'regional_mechanisms.json'
@lru_cache(maxsize=2)
def library(version):
    return json.loads(LIBRARY.read_text(encoding='utf-8-sig'))

@dataclass
class Request:
    fields:list
    question:str
    plan:Plan
    linked:bool
    focus:str
    simple:bool
    level:float|None=None

def extract(text):
    found=[FIELDS[k] for k in FIELD.findall(text)]
    if not found or found==['rain']:
        for pattern,key in [(r'\b(?:warmer|colder|cooler|hotter)\b','temperature'),
                            (r'\b(?:saltier|fresher|more saline|less saline|more salt|less salt)\b','salinity'),
                            (r'\b(?:rainier|wetter|more rain)\b','rain')]:
            if re.search(pattern,text):found=[key]
    return list(dict.fromkeys(found))

def resolve(q,history):
    """An explicit new subject takes priority over inherited context."""
    s=normalize(q)
    if s in ("how come","why so","why is that so"):s="why"
    s=re.sub(r'\b(?:both|the two) water bodies\b','both seas',s)
    s=re.sub(r'\b(?:what makes|what could make|how would you account for)\b','what explains',s)
    s=re.sub(r'\b(?:w[h]?y|whyy)\b','why',s)
    if 'bay of bengal' in s:s=re.sub(r'\bas\b(?= (?:vs|versus|and)\b)|(?<= in )as\b','arabian sea',s)
    s=re.sub(r'\b(?:salinty|salinitiy)\b','salinity',s)
    previous=history[-1] if history else {}
    old=previous.get('plan',{})
    tasks=old.get('tasks') or old.get('anchor') or []
    if not all(t.get('group_by')==['region'] and t.get('kind','summary')=='summary' for t in tasks):tasks=[]
    prior=previous.get('regional_fields') or [v for t in tasks for v in t['variables']]
    surface=bool(re.search(r'\b(?:at (?:the )?surface|near (?:the )?surface|surface waters?|near.surface|what about the surface|how about the surface)\b',s))
    if not prior and not BOTH.search(s) and len(set(BASIN.findall(s)))<2:return
    if re.search(r'\b(?:atlantic|pacific|arctic|southern ocean|mediterranean|red sea|south china|mars|future|predict|forecast|trend|phosphate|silicate|methane|plastic|carbon emissions|climate change|climate warming|satellite|enso|dipole)\b',s):return
    basins=set(BASIN.findall(s))
    pair=len(basins)==2 or bool(BOTH.search(s))
    relative=bool(prior and re.search(r'\b(?:it|there|this|that|them|these|those|they|which|so|such|here|difference|gap|contrast|result|values|pattern|why|explain|sampling|monsoons?)\b',s))
    if ('graph' in s or 'chart' in s) and re.search(r'\bexplain\b',s) and prior:
        s=re.sub(r'\b(?:graph|chart)\b','result',s)
    if prior and re.search(r'\b(?:ranking|ordering)\b',s) and re.search(r'\b(?:change\w*|flip\w*|revers\w*)\b',s):
        s+=' sampling'
    simple=bool(re.search(r'\b(?:simpl\w*|plain english|brief\w*|short\w*|one sentence|easy words|break (?:it|that|this) down)\b',s))
    focus=''
    for key,pat in [('sampling',r'sampl\w*|bias\w*|coverage|data gaps|weighting|representative'),
                    ('monsoon',r'monsoons?|season\w*|summer|winter'),
                    ('fresh',r'freshwater|rivers?|runoff|rainfall'),
                    ('mix',r'mixing|stratification|barrier layer|upwelling'),
                    ('resp',r'microb\w*|respiration|ventilation|circulation')]:
        if re.search(r'\b(?:'+pat+r')\b',s):
            focus=key
            break
    reason=bool(re.search(r'\b(?:why|how come|because|explain\w*|causes?|caused|reasons?|mechanisms?|driv(?:es?|en|ers?)|responsible|accounts? for|behind|lead[s]? to|contributes?|affects?|influence\w*|role|due to|physical processes)\b',s))
    follow=bool(prior and (relative or simple or (focus and re.match(r'^(?:and |what role|what about|how about|could |does |how )',s))))
    if prior and (re.search(r'\b(?:sampling bias|biased sample|real or sampling)\b',s) or
                  (surface and previous.get('regional_fields') and not extract(s))):
        reason=follow=True
    switch=previous.get('regional_fields') and not tasks and re.match(r'^(?:and |what about |how about |instead )',s) and extract(s)
    if switch:reason=follow=True
    if not (pair or follow):return
    if not (reason or follow and (simple or focus or re.search(r'\b(?:elaborate|more detail)\b',s))):return
    if not reason and re.search(r'\b(?:repeat|plot|graph|show|calculate|mean|median|use|restrict|compare|give|same|during)\b',s):return
    if not reason and focus and tasks and not previous.get('regional_fields') and not re.search(r'\b(?:could|does|how|can|did)\b',s):return
    fields=extract(s)
    if prior and not pair and set(prior)<={'oxygen_sat','doxy','aou'} and re.search(r'\b(?:due to|because|role|effect|impact|affect\w*|influence\w*|contribute\w*|explain\w*)\b',s):
        if fields and set(fields)<={'temperature','salinity'}:
            fields,focus=prior,'solubility'
    if prior and not switch and not pair and focus and not re.search(r'\b(?:differ\w*|higher|lower|contrast)\b',s):
        if focus=='fresh' and fields==['rain']:fields=[]
    if simple and not focus and not fields:focus=previous.get('regional_focus','')
    if not fields and (not pair or follow) and (not basins or len(basins)==1 or re.search(r'\b(?:this|that|it|they|previous|those)\b',s)):fields=prior
    if not pair and prior and not switch and fields and not set(fields)&set(prior) and not re.search(r'\b(?:differ\w*|difference|contrast|gap)\b',s):return
    if not fields or len(fields)>3:return
    if pair and not extract(s) and not re.search(r'\b(?:it|that|these|they|previous|them)\b',s):return
    if re.search(r'\b(?:cyclones?|tsunamis?|earthquakes?|pollution|tides?|typhoons?|volcan\w*|coral|fishing|bacteria|typhoon|shipping|sea level rise|El Niño|deoxygenation trend)\b',s,re.I):
        return
    if not re.search(r'\b(?:differ\w*|contrast\w*|vs|versus|compar\w*|gap|vari\w*|higher|lower|greater|less|more|warmer|cooler|colder|saltier|fresher|deeper|shallower|stronger|weaker|between|across|regional|than|both|two)\b',s) and not follow:return
    # Don't silently replace a requested calculation with a literature answer.
    combined=re.split(r'(?i)\s+(?:and\s+)?(?:explain|tell me why|why is that)\b',q,maxsplit=1)
    calc=None
    if re.match(r'^(?:please )?(?:compare|contrast|show|plot|graph|calculate)\b',s):
        if len(combined)!=2:return
        # A separate theory clause can ask for a different phenomenon entirely.
        if combined[1].strip() and not re.search(r'(?i)\b(?:why|contrast|difference|gap|result|pattern|these|that|this|it|them|they|variation|reasons?)\b',combined[1]):return
        calc=regional_pair(combined[0].strip(' ,.?'))
        if not calc or not calc.tasks:return
        fields=[t.variables[0] for t in calc.tasks]
    if not calc and re.search(r'\b(?:calculate|how many|how much|numerical|plot|graph|chart|compute|give me the values)\b',s):return
    if not calc and LEVEL.search(s) and set(fields)&(SURFACE|DIAGNOSTICS):
        return Request(fields,s,Plan(message='This variable has no selectable sampling level. Ask about a regional surface or layer difference without specifying a depth.'),False,focus,simple)
    if not calc and 'temperature' in fields and re.search(r'\b(?:warmer|cooler|colder|illustrat\w*)\b',s):
        # Preserve the existing optional SST example on unqualified temperature comparisons.
        from response_plan import attached_plan
        if attached_plan(q,history,Plan(science=q[:1800]))[1]:return
    if not pair and not extract(s) and not focus and not simple and not surface:
        # Keep unrelated new research questions with the general retrieval path.
        if not re.search(r'\b(?:it|they|them|this|there|these|those|such|so|that|result|values|pattern|comparison|difference|gap|contrast|why|higher|lower|elaborate|more detail)\b',s):return
        if re.match(r'^why\b',s) and len(s.split())>1 and not re.search(r'\b(?:it|they|them|this|there|so|that|different|difference|contrast|higher|lower|vary|gap|result|such)\b',s):return
    plan=Plan(tasks=calc.tasks if calc else [],science=q[:1800])
    linked=bool(not calc and follow and set(fields)==set(prior) and not LEVEL.search(s) and not re.search(r'\b20\d\d\b',s))
    level_match=LEVEL.search(s)
    level=float(level_match[1]) if level_match else None
    if linked and tasks:
        level=tasks[0].get('depth',tasks[0].get('pressure'))
    elif linked:
        level=previous.get('regional_level')
    if surface and not level_match:
        if level is not None and level>10:linked=False
        level=0.
    return Request(fields,s,plan,linked,focus,simple,level)

MONSOON={'doxy':'vent','aou':'vent','oxygen_sat':'vent','ph':'phstudy','salinity':'fresh',
         'nitrate':'food','chlorophyll':'food','bbp700':'food','temperature':'cool','sst':'cool','oisst':'cool',
         'thermocline':'thermo','rain':'convection','pressure':'sampling','depth_m':'sampling'}
TITLES={'mld':'Mixed layer depth','oxygen_sat':'Oxygen saturation','sigma0':'Potential density anomaly',
        'ct':'Conservative Temperature','depth_m':'Sampling depth','pressure':'Sampling pressure',
        'heat100':'Heat content in the upper 100 m','wind':'Wind speed','bbp700':'Particle backscatter',
        'sst':'Sea surface temperature','oisst':'Sea surface temperature'}

def select(v,request,db):
    sequence=db['fields'][v]
    if request.focus=='sampling':
        if v in SURFACE:
            product={'rain':'gpcp','sst':'ersst','oisst':'oisst'}.get(v,'reanalysis')
            return [product,'convection' if v=='rain' else 'monsoon']
        if v in DIAGNOSTICS:return ['coverage','profile']
        if re.search(r'\b(?:ranking|ordering|weight\w*)\b',request.question):
            return ['reeval','sampling']
        return ['coverage','sampling']
    if request.focus=='monsoon':
        preferred=MONSOON.get(v,'monsoon' if v in SURFACE else 'mix')
        if v in {'temperature','ct','sst','oisst','heat100'}:sequence=['mix','cool','saltseason']
        if v in {'salinity','halocline','pycnocline','mld','sigma0'}:sequence=['saltseason','mix','barrier']
        if v in {'chlorophyll','nitrate','bbp700'}:sequence=['food','shelf','saltseason']
        if v in {'pressure','depth_m'}:sequence=['coverage','sampling']
        if v in {'wind','wind_u','wind_v'}:sequence=['jet','vector','heatwind']
        if v in {'latent','sensible'}:sequence=[v,'heatwind']
        if v in {'rain','ph','thermocline'}:sequence=['windcycle']+sequence

        sequence=[preferred]+[x for x in sequence if x!=preferred]
    elif request.focus=='fresh' and v in {'temperature','salinity','mld','sigma0','ct','pycnocline','halocline','thermocline','sst','oisst','heat100'}:
        sequence=['fresh','cap']+sequence
    elif request.focus=='mix' and v in {'temperature','salinity','mld','thermocline','halocline','pycnocline','heat100','sst','oisst'}:
        sequence=['mix','barrier']+sequence
    elif request.focus=='resp' and v in {'doxy','oxygen_sat','aou'}:
        sequence=['resp','vent','sink']+sequence
    if 'winter' in request.question and 'mix' in sequence:
        sequence=['mix']+[k for k in sequence if k!='cool']
    # These bands steer evidence retrieval only. They are not layer definitions.
    level=request.level
    if v in {'doxy','oxygen_sat','aou'}:
        if request.focus=='solubility':
            return ['solubility','isolation','resp']
        if request.focus=='mix':
            sequence=['upoxygen' if 'upwelling' in request.question else 'isolation','vent','resp']
        if level is not None and level<=50:
            base={'doxy':'photosynthesis','aou':'utilization','oxygen_sat':'saturation'}[v]
            sequence=[base,'solubility',sequence[0] if request.focus=='mix' else 'cool']
        elif level is not None and level>=1000:
            sequence=[sequence[0],'motion','sink']
    if level is not None and level>=200 and v in {'temperature','ct','salinity','sigma0'}:
        sequence=['water','transport','motion']
        if v in {'ct','sigma0'}:sequence.insert(0,'conservative' if v=='ct' else 'sigma')
    if v=='salinity' and request.focus=='monsoon':sequence=['transport','saltseason','fresh']
    if v=='bbp700' and request.focus=='monsoon':sequence=['food','particles','ballast']
    # Prefer independent publications among relevant facts. Multiple excerpts
    # from one article may be useful but cannot serve as corroboration.
    from synthesis_v11 import publication
    limit=2 if request.simple or len(request.fields)>1 else 3
    ordered=list(dict.fromkeys(sequence))
    chosen=ordered[:limit]
    def identity(key):
        return publication(db['sources'][db['facts'][key][0]][1])
    if len({identity(k) for k in chosen})==1:
        other=next((k for k in ordered[limit:] if identity(k)!=identity(chosen[0])),None)
        if other:chosen[-1]=other
    return chosen


def sample_context(items,request):
    """Use only the actual paired summary, never infer a winner from the literature."""
    from assistant_engine import display_scope,fmt
    from analytics import region_name
    from synthesis_v11 import fragile
    from interpret import citations
    lines=[]
    for item in items:
        t=item['plan']
        if t.get('group_by')!=['region']:continue
        for o in item['outputs']:
            if o['variable'] not in request.fields:continue
            rows=[r for r in o['rows'] if r.get('count') and r.get(t['statistic']) is not None]
            audit=o.get('sensitivity',{})
            if len(rows)!=2:
                lines.append('The selected observations do not cover both regions, so there is no measured difference to explain.')
            elif not audit.get('common_months',o.get('common_months',1)):
                lines.append('The two samples have no shared calendar months. A difference between these periods cannot isolate a regional effect.')
            else:
                method=t['weighting']
                where=display_scope(t)
                if method!='reading':where+=' · '+('area-weighted cells' if method=='grid' else 'per '+method)
                if t['statistic'] not in ('mean','median','minimum','maximum','std','p25','p75','iqr','range'):continue
                values=' and '.join(f"{fmt(r[t['statistic']])}{(' '+o['unit']) if o['unit'] else ''} in the {region_name(r['region'])}" for r in rows)
                lines.append(f"For {where}, the {t['statistic']} {NAMES[o['variable']]} values were {values}.")
                if fragile(o):
                    lines.append('The ordering changes with sampling choices. A consistent basin-wide ranking is not established.')
                    if request.focus=='sampling' and len(audit.get('regions',{}))==2:
                        left,right=(audit['regions'][k] for k in ('ARABIAN_SEA','BAY_OF_BENGAL'))
                        for basis in ('float','profile','grid','reading'):
                            if basis==method or any(a.get(basis) is None or a.get(method) is None for a in (left,right)):continue
                            if (left[method]-right[method])*(left[basis]-right[basis])<0:
                                desc='area-weighted sampled cells' if basis=='grid' else 'equal weight per '+basis
                                lines.append(f"With {desc}, the means are {fmt(left[basis])} in the Arabian Sea and {fmt(right[basis])} in the Bay of Bengal ({o['unit']}).")
                                break
    if not lines:return ''
    return ' '.join(dict.fromkeys(lines))+'\n\n'+citations(items)

@lru_cache(maxsize=1)
def indexed_notes(version):
    path=LIBRARY.parent/'v10'/'passages.json'
    docs=json.loads(path.read_text(encoding='utf8'))
    return {(d['ordinal'],hashlib.sha256(d['text'].encode()).hexdigest()):d for d in docs}

def support(db,key,claim):
    """Match curated paraphrases to original paragraphs only with identical provenance."""
    from synthesis_v11 import publication
    source_id=db['facts'][key][0]
    title,url=db['sources'][source_id]
    locator=db['passages'].get(key)
    path=LIBRARY.parent/'v10'/'passages.json'
    if locator and path.exists():
        ordinal,digest,anchor=locator
        doc=indexed_notes(path.stat().st_mtime_ns).get((ordinal,digest))
        if doc and publication(doc['url'])==publication(url) and anchor in doc['text']:
            sentence=next(t for t in re.split(r'(?<=[.?!])\s+(?=[A-Z])',doc['text']) if anchor in t)
            return dict(doc,page=None,evidence=[sentence],claims=[claim],mechanism=key)
    return dict(source='regional_notes/'+title+'-summary.txt',page=None,url=url,text=claim,
                evidence=[claim],mechanism=key)

def render(req,policy,context):
    db=library(LIBRARY.stat().st_mtime_ns)
    refs=[]
    lines=[]
    seen=set()
    for v in req.fields:
        facts=select(v,req,db)
        for key in facts:
            if key in seen:continue
            seen.add(key)
            _,full,plain=db['facts'][key]
            claim=plain if req.simple else full
            h=support(db,key,claim)
            refs.append(h)
            lines.append(f"{claim} [{len(refs)}]")
    if 'one sentence' in req.question and not context:
        lines=[lines[0].split('. ')[0].rstrip('.')+'. [1]']
        refs[0]=dict(refs[0],claims=[lines[0].split(' [1]')[0]])
    body,hits=scientific('\n\n'.join(lines),refs,replace(policy,depth='normal'))
    if not hits:return body,hits
    names=' and '.join(TITLES.get(v,NAMES[v]) for v in req.fields)
    subject=names if names.startswith('pH') else names[0].upper()+names[1:]
    heading=f'**{subject} in the Arabian Sea and Bay of Bengal**'
    if req.level is not None and req.level<=10 and not context and not req.plan.tasks:
        heading=f'**Near-surface {names} in the Arabian Sea and Bay of Bengal**'
    if req.focus=='sampling':heading=f'**Could sampling explain the difference in {names}?**'
    if req.focus=='monsoon':heading=f'**How the monsoon affects the {names} comparison**'
    caveats=[]
    if context and not req.plan.tasks:
        if 'no shared calendar months' in context or 'do not cover both' in context:
            heading+='\n\n'+context
        else:caveats.append(context)
    if req.focus=='sampling' and not set(req.fields)&SURFACE:
        caveats.append('Compare the same months and locations in each sea, then check whether giving each float equal weight changes the result.')
    if req.focus=='monsoon' and set(req.fields)<={'depth_m','pressure'}:
        caveats.append('A seasonal change in sampling levels alone cannot demonstrate a monsoon effect.')
    if req.focus=='sampling' and set(req.fields)<=SURFACE:
        caveats.append('Check that both regional estimates cover the same months and comparable grid areas. The mix of seasons can affect their means.')
    if req.focus=='monsoon' and 'ph' in req.fields:
        caveats.append('A summer observation alone cannot tell us how pH changes between monsoons.')
    if context or req.plan.tasks:
        caveats.append('The comparison alone cannot establish a cause. These mechanisms are possible explanations for the observations.' if req.focus!='sampling' else 'This comparison cannot establish how much of the difference is due to sampling.')
    elif re.search(r'\b(?:always|never|higher|lower|greater|warmer|cooler|more|less|deeper|shallower|saltier|stronger|weaker)\b',req.question):
        caveats.append('The direction of the difference is not established for every location or season. Compare matched observations before assuming this ordering.')
    if req.level is not None and req.level>=200 and 'salinity' in req.fields and req.focus!='sampling':
        caveats.append('Surface evaporation or rainfall alone cannot explain this subsurface salinity contrast.')
    if LEVEL.search(req.question) or re.search(r'\b20\d\d\b',req.question):
        caveats.append('These studies provide general context. They do not identify the cause at the exact level or date requested.')
    if req.simple and not context:caveats=caveats[:1]
    if 'one sentence' in req.question and not context:
        heading=''
        caveats=[]
    lead,divider,bib=body.partition('**Scientific references**')
    return '\n\n'.join(x for x in [heading,lead.strip(),*caveats,divider+bib] if x),hits
