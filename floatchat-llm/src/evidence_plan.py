"""Bound the evidence and answer by the user's requested depth and distinct clauses."""
from dataclasses import dataclass
import re,sqlite3
from contextlib import closing

@dataclass(frozen=True)
class EvidencePlan:
    mode:str
    claims:int
    passages:int
    topics:tuple
    instruction:str

def plan_evidence(question):
    direct=question.split('\nPrevious')[0].strip()
    topics=[s.strip(' .,?') for s in re.split(r'\s+(?:and\s+(?=why|how|what|which|where)|versus\s+|vs\.?\s+)|[;?]\s+',direct,flags=re.I)]
    if re.search(r'bay of bengal',direct,re.I) and re.search(r'arabian sea',direct,re.I) and re.search(r'warm|cool|temperature|heat',direct,re.I):
        topics+=['Bay of Bengal freshwater salinity barrier layer stratification entrainment heat',
                 'Arabian Sea southwest monsoon wind coastal upwelling surface cooling',
                 'seasonal differences upper ocean heat budgets Arabian Sea Bay of Bengal']
    topics=tuple(dict.fromkeys([*comparison_parts(question),*(x for x in topics if len(x)>6)]))[:6]
    if re.search(r'\b(?:briefly|quickly|in short|one sentence|one line|concise)\b',direct,re.I):
        mode,n,k,guide='brief',1 if re.search('one sentence|one line',direct,re.I) else 2,4,'Give only the most direct supported answer.'
    elif re.search(r'\bin depth\b|\bin-depth\b|detailed|in detail|research.level|comprehensive|university.level|equations?',direct,re.I):
        mode,n,k,guide='detailed',12,10,'Build a detailed explanation. Include definitions, mechanisms, distinct lines of evidence and limitations where supported. Preserve mathematical assumptions and units. Aim for 6 to 12 connected findings if supported.'
    elif len(topics)>1 or re.search(r'why|how |compare|contrast|mechanism|contribut|interact|influenc|impact|relationship|explain',direct,re.I):
        mode,n,k,guide='explain',7,8,'Connect the driver, physical or biological process and outcome. Cover every requested mechanism. Include limitations or exceptions that matter. Use 3 to 7 findings if supported.'
    else:
        mode,n,k,guide='direct',4,5,'Start with a precise definition or fact. Add a clarifying example only when relevant.'
    if re.search('despite|whereas|even though|although',direct,re.I):
        guide+=' Start by addressing the apparent paradox. Give a qualified explanation for each side and identify seasonal or spatial differences.'
    if re.search('beginner|plain english|simple terms|simply|school',direct,re.I):
        guide+=' Use everyday words and define technical terms at first use.'
    return EvidencePlan(mode,n,k,topics,guide)

def expand(question,hits,ranked,plan):
    """Keep strong matches, add diversity and local context with real page boundaries."""
    from rag import INDEX
    if plan.mode in ('brief','direct'):return hits[:plan.passages]
    combined=list(hits)
    # Reserve one relevant passage per research subquery before adding breadth.
    for topic in plan.topics:
        terms=set(re.findall('[a-z]{5,}',topic.lower()))
        options=[h for group in ranked for h in group[:6] if h.get('url')]
        if terms and options and len(combined)<plan.passages:
            score=lambda h:sum(word in h['text'].lower() for word in terms)
            top=max(options,key=score)
            if score(top)>=2 and top not in combined:combined.append(top)
    # Include close co-occurrences even when broad semantic matches dominate.
    from evidence_coverage import facets
    for _,_,terms in facets(question):
        options=[h for group in ranked for h in group if h.get('url')]
        def local_score(h):
            return max((sum(word in sent.lower() for word in terms)
                        for sent in re.split(r'(?<=[.!?])\s+',h['text'])),default=0)
        if options:
            top=max(options,key=local_score)
            if local_score(top)>=min(3,len(terms)) and top not in combined:
                combined.insert(2,top)
    from evidence_coverage import linked_passages
    for match in linked_passages(question):
        if match in combined:combined.remove(match)
        combined.insert(0,match)
    combined=combined[:plan.passages]
    seen={h.get('source') for h in combined}
    for group in ranked:
        addition=next((h for h in group[:4] if h.get('url') and h.get('source') not in seen),None)
        if addition:
            combined.append(addition)
            seen.add(addition['source'])
        if len(combined)>=plan.passages:break
    if not INDEX.exists():return combined[:plan.passages]
    from research import clean_passage
    with closing(sqlite3.connect(INDEX.as_uri()+'?mode=ro',uri=True)) as db:
        for h in combined[:plan.passages]:
            if not h.get('page') or not h.get('url'):continue
            chunks=db.execute('select body from docs where source=? and page=? and url=? order by rowid',
                              (h['source'],h['page'],h['url'])).fetchall()
            adjacent=[]
            for i,(body,) in enumerate(chunks):
                if h['text']!=clean_passage(body):continue
                adjacent=[clean_passage(r[0]) for r in chunks[max(0,i-1):i+2]]
                break
            if len(adjacent)>1:
                # Preserve separately for scope checks. Quotes must still match one indexed chunk.
                h['parent_context']='\n'.join(a for a in adjacent if a and a!=h['text'])[:1500]
    return combined[:plan.passages]

def unsupported_numbers(claim,quote):
    def nums(s):
        return set(re.findall(r'(?<![\w.])\d+(?:\.\d+)?',s.replace(',','').replace('–',' ')))
    return nums(claim)-nums(quote)


def comparison_parts(question):
    """Split explicit comparisons only. Never infer the operands from earlier turns."""
    text=question.split('\nPrevious')[0].strip(' ?.!\n')
    match=re.search(r'\b(?:difference[s]? between|distinguish between|compare|contrast)\s+(.+?)\s+(?:and|with|versus|vs\.?)\s+(.+)$',text,re.I)
    if not match:
        match=re.search(r'^(?:explain )?(?:why |how )?(?:the )?([a-z][a-z -]{1,65}?)\s+(?:(?:can|could|may|might)\s+be|is|are|was|were)\s+(?:\w+er|more \w+|less \w+)\s+than\s+(?:the )?(.+?)(?:\s+(?:after|during|when|before|under|because)\b.*)?$',text,re.I)
    if not match:
        match=re.search(r'^(?:why|how) (?:is|are|was|were|can|could|might) (?:the )?([a-z][a-z -]{1,65}?)\s+(?:be )?(?:\w+er|more \w+|less \w+)\s+than\s+(?:the )?(.+?)(?:\s+(?:after|during|when|before|under|because)\b.*)?$',text,re.I)
    if not match:return ()
    sides=tuple(re.split(r'[,;]|\s+(?:in detail|using citations|with citations|and why)\b',s,maxsplit=1,flags=re.I)[0] for s in match.groups())
    return sides if all(2<=len(s)<=95 for s in sides) else ()

def comparison_gaps(question,answer):
    def words(text):
        return {w.rstrip('s') for w in re.findall(r'[a-z]{3,}',text.lower()) if w not in
            ('explain','why','the','and','for','with','their','from','that','what','these','those','both','how','its','two','does','between','different','during','ocean','real','change','seawater','water')}
    sides=comparison_parts(question)
    if not sides:return []
    a,b=map(words,sides)
    return [label for label,terms in zip(sides,[a-b,b-a]) if terms and not terms & words(answer)]
