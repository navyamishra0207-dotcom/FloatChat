"""Interpret conceptual questions and find source-linked notes without a network."""
import re
import sqlite3
from contextlib import closing
from functools import lru_cache
from measurement_language import distance,correct

TERMS="""upwelling downwelling wind winds phytoplankton plankton photosynthesis
respiration stratification circulation ventilation mixing evaporation rainfall
freshwater monsoon cyclone heatwave oxygenation hypoxia decomposition nutrients
carbonate shells corals oysters acidification eutrophication remineralization
microbial bacteria fluorescence buoyancy quenching salinity warming seawater
barrier layer currents productivity explain causes affect impact difference
oceanic organisms blooms algae temperature salinity dissolved oxygen nitrogen
chlorophyll solubility density salinity thermocline halocline pycnocline""".split()
TERMS=set(TERMS)|{'describe','mechanism','biogeochemical','sensor','drift','aerobic','equilibrium','thermal','measurements','heatwaves','budgets','runoff','readings','marine','daylight','algal'}
SHORT={'whats':'what is','wht':'what','wats':'what is','wy':'why','whyy':'why',
       'hw':'how','pls':'please','plz':'please','omz':'oxygen minimum zone',
       'co2':'carbon dioxide','co₂':'carbon dioxide','o₂':'oxygen','o2':'oxygen',
       'bob':'Bay of Bengal','phytoplanktons':'phytoplankton'}

@lru_cache(maxsize=2048)
def repair(word):
    w=word.lower()
    if w in SHORT:return SHORT[w]
    if w in TERMS or w in ('different','affected','current','relative') or len(w)<5 or len(w)>19:return word
    fixed=correct(w)
    if fixed!=w:return fixed
    choices=[]
    for term in TERMS:
        limit=2 if len(term)>=10 and w[:2]==term[:2] else 1
        if abs(len(w)-len(term))<=limit and (w[0]==term[0] or w[-1]==term[-1]):
            d=distance(w,term)
            if d<=limit:choices.append((d,term))
    choices.sort()
    if not choices or len(choices)>1 and choices[0][0]==choices[1][0]:return word
    return choices[0][1]

def clean(q):
    q=re.sub(r'\brea[l]?[ -]time\b','real-time',q,flags=re.I)
    return re.sub(r'\b[\w₂]+\b',lambda m:repair(m[0]),q.strip().replace('’',"'"))

CONTEXT='\nPrevious question for context only: '
def conceptual(q,history):
    text=clean(q)
    if (re.match(r'^(?:which (?:factors|processes|mechanisms)|what does .+ mean (?:for|in)|how (?:is|are) .+ (?:different|difference|distinct) from)\b',q,re.I)
            and not re.search(r'\d|our data|calculate|dataset|graph|plot|how many|highest|lowest',q,re.I)):
        return q.strip()[:1800]
    if re.match(r'^(?:why|explain|how (?:can|does|do))\b',text,re.I) and not re.search(r'\d|dataset|our data|compute|calculate|show me',text,re.I) and re.search(r'\b(?:averaging|vector|scalar|magnitude|mean wind|average wind|wind speed average)\b',text,re.I):
        return text[:1800]
    if (re.search(r'\b(?:readings|observations)\b',text,re.I)
        and re.search(r'\b(?:quality control|real[- ]time|delayed[- ]mode|adjusted|raw|calibrat\w*|drift)\b',text,re.I)
        and re.match(r'^(?:(?:please|can you|could you) )?(?:describe|help me understand|explain|walk me through|what can you tell me about|why|how do)\b',text,re.I)
        and not re.search(r'\d|\b(?:mean|count|how many|median|plot|graph|show|compare|calculate|range)\b',text,re.I)):
        return text[:1800]
    if re.search(r'\d|\b(?:average|median|maximum|minimum value|yearly|monthly|count|plot|graph|chart|calculate|dataset|our data|at depth|readings|observations|rank|instead|same calculation)\b',text,re.I):return
    if re.search(r'\bmean\b',text,re.I) and not re.search(r'\bmean[?.! ]*$',text,re.I):return
    if re.search(r'\b(?:compare|difference between)\b',text,re.I) and re.search(r'both seas|arabian sea|bay of bengal',text,re.I):return
    follow=re.search(r'\b(?:this|that|these|those|it|its|they|them|their|there|so)\b|^(?:and |why\??$|what about |how about )',text,re.I)
    previous=history[-1].get('plan',{}) if history else {}
    if follow and previous.get('science') and not previous.get('tasks') and not re.match(r'^(?:what is|explain|define) (?!it\b|this\b|that\b|their\b|its\b|those\b|these\b)',text,re.I):
        topic=previous['science'].split(CONTEXT)
        return text[:800]+CONTEXT+' / '.join(dict.fromkeys([topic[0][:350],topic[-1].split(' / ')[-1][:350]]))
    if follow and previous.get('tasks'):return
    intro=r"^(?:(?:could|would|can) you |please )*(?:why\b|how (?:does|do|can|would|is|are)\b|what (?:causes|drives|happens|makes|role|distinguishes)\b|(?:explain|describe|define|clarify)\b|(?:what can you )?tell me about\b|walk me through\b|help me understand\b|what(?:'s| is| are) (?:an? |the difference|the role))"
    if re.search(intro,text,re.I) or (re.search(r'\b(?:upwelling|eutrophication|acidification|photosynthesis|stratification|quenching|hypoxia|buoyancy|ventilation|respiration)\b',text,re.I)
        and not re.search(r'\b(?:compare|show|data|how many|give me)\b',text,re.I)):
        return text[:1800]

def note_answer(question):
    """Use only intact indexed reference notes, with a conservative overlap requirement."""
    from rag import INDEX,STOP
    if not INDEX.exists():return
    def words(s):
        return {w.rstrip('s') for w in re.findall('[a-z]{4,}',s.lower())
                if w not in STOP and w not in ('about','explain','please','ocean','seawater','water','oceanic','cause','causes','affect','role','happens','called','describe','define','help','understand','could','tell','walk','through','these','those','does','would','happen','their','arabian','bengal','scientific','citations','context','only','previous','question')}
    direct,_,prior=question.partition(CONTEXT)
    from retrieval_v8 import method_passages
    methods=method_passages(question)
    if methods and not re.search(r'\d|\b(?:prove|predict|forecast|alien|martian|mars|fictional)\b',direct,re.I):
        hits=[dict(h,evidence=[h['text']]) for h in methods[:2]]
        return '\n\n'.join(h['text']+f' [{i}]' for i,h in enumerate(hits,1)),hits
    if re.search(r'\d|\b(?:prove|predict|forecast|alien|martian|mars|fictional)\b',direct,re.I):return
    focus=words(direct)-{'simple','term','plain','english','matter','work','briefly','example','please'}
    focus-=set('detail detailed physical biological proces behind mechanism limitation terms introduction overview'.split())
    if not focus:return
    choices=[]
    for source,body,url,page in _notes(INDEX,INDEX.stat().st_mtime_ns):
        if any(b in direct.lower() and b not in body.lower() for b in ('arabian sea','bay of bengal')):continue
        tokens=words(body)
        title=words(source.split('/')[-1].replace('-',' '))
        overlap=focus & tokens
        anchors=overlap-{'surface','oxygen','temperature','depth','salinity','cold','warm','float','argo','level','change','wind','fish','nutrient','light','density'}
        if not anchors and len(overlap)<2 and not (overlap and (focus&title)-overlap):continue
        if len(overlap)<2 and not (focus&title)-overlap and (not any(w in TERMS and len(w)>=7 for w in anchors) or len(focus)>3):continue
        # Prefer specific title matches and complete evidence in one sentence.
        strongest=max(len(words(s)&focus) for s in body.split('.'))
        score=len(overlap)+.45*len(focus&title)+.35*len(words(prior)&tokens)+.15*strongest
        # Prefer exact neighboring terms over a scattered bag of words.
        parts=re.findall('[a-z]{3,}',direct.lower())
        normalized=body.lower().replace('-',' ')
        score+=.6*sum(a+' '+b in normalized for a,b in zip(parts,parts[1:]) if a not in STOP and b not in STOP)
        choices.append((score,source,body,url,page))
    if not choices:return
    choices.sort(reverse=True)
    top=[x for x in choices if x[0]==choices[0][0]]
    if len(top)>1:
        if len(top)>2 or top[0][0]<2.5:return
        from evidence_plan import plan_evidence
        plan=plan_evidence(question)
        top.sort(key=lambda row:len(row[2]),reverse=plan.mode=='detailed')
        if plan.mode in ('brief','direct'):top=top[:1]
    evidence=[dict(source=s,text=b,url=u,page=p,evidence=[b]) for _,s,b,u,p in top]
    body='\n\n'.join(f"{h['text']} [{i}]" for i,h in enumerate(evidence,1))
    return 'From the local reference library — '+body,evidence


@lru_cache(maxsize=2)
def _notes(path,stamp):
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as db:
        return db.execute("SELECT source,body,url,page FROM docs WHERE source LIKE '%-summary.txt' AND url LIKE 'https://%'").fetchall()
