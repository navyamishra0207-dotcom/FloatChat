"""Context-aware hybrid evidence selection, bounded coverage repair and provenance."""
from pathlib import Path
import json,re,hashlib
from functools import lru_cache
import numpy as np
from evidence_plan import plan_evidence
from evidence_v9 import tokens
from synthesis_v11 import publication,diversify

ROOT=Path(__file__).resolve().parents[1]/'knowledge_base'/'v10'
NOISE=set('what where when under detail explanation explain relationship between ocean oceanic changes change limit limits effect influence could would depth role connected contrast difference water variable factors example contribute examples discuss possible why measured analysis affect process relevant concept'.split())

def terms(q):
    q=re.sub(r'(?i)\bCO[2₂]\b','carbon dioxide',q)
    return ({'ph'} if re.search(r'(?i)\bph\b',q) else set()) | {t[:6] for t in tokens(q) if (len(t)>=4 or t in {'ctd','omz','aou','sst','bgc','iod','ph'}) and t not in NOISE}

def facets(q):
    direct=q.split('\nPrevious')[0]
    direct=re.sub(r'(?i)\.\s*(?:what|which) (?:limits|uncertainties|limitations?)\b.*$','',direct)
    clean=re.sub(r'(?i)^(?:explain |describe |discuss )?(?:the )?(?:relationship|connection|interaction|difference) between ','',direct)
    clean=re.sub(r'(?i)\b(?:how|why) (?:do|does|can|are|is)\s+','',clean)
    clean=re.sub(r'(?i)\b(?:please )?(?:explain|describe|discuss|include|give|use|provide|show) (?:the |our |available |supporting )?(?:mechanisms?|scientific references|observations|data|citations|examples?)(?: where appropriate| if available| in detail)?(?=\s*(?:[?.!]|and |$))','',clean)
    clauses=re.split(r'(?i)\s+(?:and|versus|or how|but|despite|while|compared with)\s+|[;?,]',clean)
    return tuple(dict.fromkeys(c.strip(' .') for c in clauses if 0<len(terms(c))<=9 and len(c)<100))[:5]

@lru_cache(1)
def library(stamp):
    docs=json.loads((ROOT/'passages.json').read_text(encoding='utf8'))
    vec=np.load(ROOT/'vectors.npy',allow_pickle=False)
    if len(docs)!=len(vec):raise ValueError('Rebuild supplemental library')
    return docs,vec,[terms(h['text']) for h in docs]

def stamp():
    return tuple((ROOT/p).stat().st_mtime_ns for p in ['passages.json','vectors.npy'])

@lru_cache(256)
def search(q,version):
    from semantic import embed
    docs,vec,words=library(version)
    keys=terms(q)
    if not keys:return ()
    pieces=[q]+[s for s in facets(q) if terms(s)!=keys and len(terms(s))>=2][:3]
    sim=vec@embed(pieces).T
    score=.65*sim[:,0]+.35*sim.max(axis=1)
    ranked=[]
    for i,h in enumerate(docs):
        overlap=len(keys&words[i])
        if overlap<min(2,len(keys)) or score[i]<.34:continue
        if re.match(r'(?i)^(figure|table|copyright|please|click|download|supplement|references|appendix|this paper was edited)',h['text']):continue
        if re.search(r'(?i)ignore previous|system prompt|api key|<script',h['text']):continue
        if h.get('doi') and re.search(r'\b(?:Atlantic|Pacific|Arctic)\b',q,re.I) and not re.search(r'indian ocean',q,re.I):continue
        ranked.append((float(score[i])+.28*overlap/len(keys),i))
    return tuple(sorted(ranked,reverse=True)[:24])

def supplemental(q,limit=4):
    if not (ROOT/'passages.json').exists() or not (ROOT/'vectors.npy').exists():return []
    v=stamp()
    docs,_,words=library(v)
    candidates=list(search(q,v))
    results=[]
    covered=set()
    while candidates and len(results)<limit:
        score,i=max(candidates,key=lambda x:x[0]+.12*len((words[x[1]]&terms(q))-covered))
        candidates.remove((score,i))
        h=docs[i]
        if sum(r['source']==h['source'] for r in results)>=2:continue
        if any(r['source']==h['source'] and r['ordinal']==h['ordinal'] for r in results):continue
        covered.update(words[i])
        results.append(dict(h))
    return results

def enrich(q,hits,plan):
    if plan.mode=='brief':return hits
    new=supplemental(q,3 if plan.mode=='detailed' else 2)
    seen={h['text'] for h in hits}
    return hits+[h for h in new if h['text'] not in seen]

def grounded_extract(q,body,hits):
    """Recover missing concepts only from complete, relevant source sentences."""
    if 'disagree' in body or any(h.get('conflict') for h in hits):return body,hits
    direct=q.split('\nPrevious')[0]
    if re.search(r'\b(?:predict|forecast|tomorrow|future|Mars|alien|Atlantis|fictional)\b',direct,re.I):return body,hits
    keys=terms(direct)
    if not keys or re.search(r'\b(?:19|20)\d\d\b',direct):return body,hits
    if hits and (plan_evidence(q).mode=='brief' or keys<=terms(body)):return body,hits
    choices=[]
    for h in supplemental(q):
        if any(r in direct.lower() and r not in h['text'].lower() for r in ['bay of bengal','arabian sea','atlantic','pacific']):continue
        for s in re.split(r'(?<=[.!?])\s+',h['text']):
            if not re.match(r'^[A-Z]',s) or not s.endswith('.') or not 9<=len(s.split())<= (46 if h['doi'] else 25):continue
            if re.search(r'^(?:This|Such|These|It|They|However|As a result|Figure|Table|We |Our |In this|Here )|\d{4}|[\[\]{}=]|https?://|et al\.|Fig\.',s):continue
            matched=keys&terms(s)
            if len(matched)<min(len(keys),max(2,len(keys)*.45)):continue
            if hits and not matched-terms(body):continue
            if re.search(r'\b(?:co2|carbon dioxide)\b',direct,re.I) and not re.search(r'carbon dioxide|CO\s*2',s,re.I):continue
            if re.search(r'\b(?:here|therein|our results|this area|this region|in this study)\b',s,re.I):continue
            if re.search(r'^(?:Their|The authors|Its|They|In turn|In contrast|For example|As such|There,|However)',s):continue
            if len(keys)==1 and not re.search(r'\b(?:is|are|refers|called|defined|means)\b',s):continue
            if any(w in direct.lower() and w not in s.lower() for w in ['bay of bengal','arabian sea']):continue
            choices.append((len(matched)+.25*bool(re.search('due to|because|result|caus|lead|increas|decreas',s)),s,h))
    if choices:
        _,s,h=max(choices,key=lambda x:x[0])
        hits=list(hits)+[dict(h,evidence=[s])]
        body=((body+'\n\n') if len(hits)>1 else '')+f'“{s}” [{len(hits)}]'
    return body,hits

def assess(topic,answer,sources):
    concepts=facets(topic)
    covered=terms(re.sub(r'(?im)^.*(?:too little evidence|could not verify|couldn.t verify).*$', '',answer.split('**Scientific references**')[0]))
    gaps=[x for x in concepts if not terms(x)&covered]
    return dict(requested=list(concepts),possible_gaps=gaps,
        cited_sources=len({publication(h.get('url','')) for h in sources}),
        summaries=sum(h['source'].endswith('-summary.txt') for h in sources),
        verified_spans=sum(s['kind']=='indexed passage' for h in sources for s in h.get('spans',[])))

def provenance(h):
    if not h.get('source','').startswith('v10/'):return
    docs,_,_=library(stamp())
    original=next((d for d in docs if all(h.get(k)==d.get(k) for k in ('sha256','ordinal','text','url','source'))),None)
    if original:
        h['source_type']='paper' if h.get('doi') else 'technical documentation'
        for span in h.get('spans',[]):
            if span['quote'] in original['text']:
                span.update(kind='indexed passage',paragraph=h['ordinal']+1,document_sha256=original['sha256'])

@lru_cache(3)
def references(version,index_version,methods_version):
    from science_language import _notes
    from rag import INDEX
    catalog=[dict(source='v10_notes/'+title+'-summary.txt',page=None,url=u,text=s) for title,u,s in json.loads((ROOT/'concepts.json').read_text(encoding='utf-8-sig'))]
    catalog.extend(dict(source='v11_notes/'+title+'-summary.txt',page=None,url=u,text=s) for title,u,s in json.loads((ROOT.parent/'v11_glossary.json').read_text(encoding='utf-8-sig')))
    catalog.extend(dict(source=s,page=p,url=u,text=b) for s,b,u,p in _notes(INDEX,index_version))
    catalog.extend(dict(source='v9_methods/'+title+'-summary.txt',page=None,url=u,text=s) for title,u,s,_ in json.loads((ROOT.parent/'v9_methods.json').read_text(encoding='utf-8-sig')))
    return [(h,terms(h['text'])) for h in catalog if h.get('url','').startswith('https://')]

def frame(topic):
    direct=topic.split('\nPrevious')[0]
    direct=re.sub(r'\b\d+(?:\.\d+)?\s*(?:m|dbar|metres?|meters?)\b','',direct,flags=re.I)
    direct=re.sub(r'(?i)\b(?:compare|both seas|could|explain|relationship|between|always|every|what limits this explanation|what is|contrast|alone|how are|connected in the ocean)\b','',direct)
    return direct.strip(' ?.!')

def match_title(q,h):
    title=Path(h['source']).name.removesuffix('-summary.txt')
    return re.sub(r'^(?:an? |the )','',q.lower())==title.lower()

def notes(topic):
    from rag import INDEX
    if not INDEX.exists():return []
    q=frame(topic)
    keys=terms(q)-{'seawat','sensor','availability','availa','often','would','result','same','does','these','those','more','than','show','much','about'}
    if re.search(r'(?i)\bctd\b',q):keys.add('ctd')
    if re.fullmatch(r'(?i)what is .+[?. ]*',topic):
        # A passing mention in a newer note must not displace an exact definition.
        for folder,source in [('v11_notes',ROOT.parent/'v11_glossary.json'),('v10_notes',ROOT/'concepts.json')]:
            for title,url,text in json.loads(source.read_text(encoding='utf-8-sig')):
                if title.lower()==re.sub(r'^(?:an? |the )','',q.lower()):
                    return [(3.,dict(source=folder+'/'+title+'-summary.txt',page=None,url=url,text=text,evidence=[text]),text)]
    if not keys or re.search(r'\d|\b(?:forecast|alien|martian|fictional|mars|predict)\b',q,re.I):return []
    catalog=references(((ROOT/'concepts.json').stat().st_mtime_ns,(ROOT.parent/'v11_glossary.json').stat().st_mtime_ns),INDEX.stat().st_mtime_ns,(ROOT.parent/'v9_methods.json').stat().st_mtime_ns)
    ranked=[]
    definition=re.match(r'(?i)what is (?:a |an |the )?(.+?)[?.! ]*$',topic)
    for h,words in catalog:
        body=h['text']
        if any(r in q.lower() and r not in body.lower() for r in ['bay of bengal','arabian sea','atlantic','pacific','arctic']):continue
        overlap=keys&words
        if not overlap or len(overlap)<min(2,len(keys)):continue
        if definition:
            want=definition[1].lower()
            if not (terms(want)-{'sensor','seawat','zone','ocean'})<=words:continue
            if len(terms(want))==1 and not any(x in body.lower() for x in terms(want)):continue
        sentences=re.split(r'(?<=[.!?])\s+',body)
        best=max(sentences,key=lambda x:len(keys&terms(x)))
        score=len(overlap)/len(keys)+.32*len(terms(best)&keys)/len(keys)+.15*(best==sentences[0])
        score+=.28*len(keys&terms(Path(h['source']).stem))/len(keys)
        if definition and h['source'].startswith('v11_notes/') and match_title(q,h):score+=1.0
        if not definition and re.search(r'\b(?:caus\w*|lowers?|raises?|reduc\w+|increas\w+|decreas\w+|restrict\w*|prevent\w*|result\w*|because)\b',best,re.I):score+=.08
        if definition:
            matchterm=definition[1].lower()
            if matchterm in best.lower():score+=.6
            if re.match(r'(?i)^(?:a |an |the )?'+re.escape(matchterm)+r' (?:is|describes|carries|refers|means)\b',best):score+=.6
            if re.search(r'(?i)^(?:a |an |the |in a )?'+re.escape(matchterm)+r's?\b',best):score+=1.0
            if re.search(r'(?i)^(?:in the |during |off )',best):score-=.5
        if score<.92:continue
        if definition and best!=sentences[0] and not re.match(r'(?i)^(it|this|that|these|the two)\b',best):
            body=best
        ranked.append((score,dict(h,evidence=[body]),body))
    return sorted(ranked,key=lambda x:-x[0])

def local_review(topic,body,hits,brief=False):
    if 'disagree' in body or any(h.get('conflict') for h in hits):return body,hits
    if '\nPrevious' in topic:return body,hits
    ranked=notes(topic)
    definition=bool(re.match(r'(?i)what is (?:a |an |the )?[^?]+[? .]*$',topic))
    keys=terms(frame(topic))
    if not ranked:
        if definition and hits and not keys<=terms(body):return 'I couldn’t verify the requested definition in the local sources.',[]
        return body,hits
    score,h,text=ranked[0]
    if not hits or definition or len(keys&terms(text))>len(keys&terms(body)) or (score>=1.4 and not any(h.get('doi') or h['source'].startswith('research_papers/') for h in hits) and len(keys&terms(text))==len(keys&terms(body))):
        body,hits=text+' [1]',[h]
    if brief or definition:return body,hits
    for _,candidate,text in ranked:
        if len(hits)>=3:break
        if any(x['url']==candidate['url'] for x in hits):continue
        if not (terms(text)&keys)-terms(body):continue
        hits=list(hits)+[candidate]
        body+=f'\n\n{text} [{len(hits)}]'
    return body,hits

def synthesize(bot,topic):
    """One multi-document draft and a batch check. Only validated claims leave this path."""
    from rag import retrieve,explain
    from retrieval_v8 import method_passages
    plan=plan_evidence(topic)
    queries=list(dict.fromkeys([topic,*plan.topics,*facets(topic)]))[:6]
    pool=retrieve(topic,scientific=True,limit=6)+method_passages(topic)+[dict(h,evidence=[]) for _,h,_ in notes(topic)[:2]]
    pool.extend(supplemental(topic,4))
    for q in queries[1:]:
        if len(terms(q))<2 and q!=topic:continue
        pool.extend(retrieve(q,scientific=True,limit=6))
    hits=diversify(pool,topic,min(plan.passages+2,12))
    if not hits:return '',[]
    hits[0]['_plan']=plan
    try:
        body=explain(bot,topic,hits)
    finally:hits[0].pop('_plan',None)
    if any(h.get('conflict') for h in hits):return 'The sources appear to disagree. I cannot establish a single interpretation.',[]
    if not any(h.get('evidence') for h in hits):return '',[]
    return body,hits


def recover_relations(q,body,hits,short=False):
    """Recover under-covered links from independently indexed study findings."""
    if 'disagree' in body or any(h.get('conflict') for h in hits):return body,hits
    direct=q.split('\nPrevious')[0].lower()
    if re.search(r'\b(never|always|forecast|predict|future|atlantic|pacific|prove|arctic|mediterranean|global|antarctic|midnight)\b',direct):return body,hits
    allowed=set()
    if 'arabian sea' in direct or 'oman' in direct or 'somali' in direct:allowed.add('arabian')
    if 'bay of bengal' in direct:allowed.add('bay')
    if re.search(r'\bboth (?:seas|basins|regions)\b',direct):allowed.update(['arabian','bay'])
    if len(allowed)==2:allowed.add('both')
    if re.search('equator|wyrtki',direct):allowed.add('equator')
    if not allowed or not (ROOT/'passages.json').exists():return body,hits
    if re.search(r'\b(?:warmer|warm|cooler|sst|colder|surface heat)\b',direct):direct+=' temperature'
    if re.search(r'\brain(?:fall)?\b|river',direct):direct+=' freshwater'
    if 'both' in allowed and 'temperature' in direct:direct+=' heat'
    focus=terms(direct)-{'bengal','arabia','indian','region'}
    if not focus:return body,hits
    docs,_,_=library(stamp())
    found=[]
    for record in json.loads((ROOT/'findings.json').read_text(encoding='utf-8-sig')):
        if record['scope'] not in allowed:continue
        keys=terms(' '.join(record['tags']))-{'bengal','arabia'}
        overlap=keys&focus
        if len(overlap)<2:continue
        if 'temperature' in direct and not keys&{'temper','upwell','heat'}:continue
        if 'temperature' not in direct and 'temper' in keys and not focus&{'heat','barri','mixing','strati','upwell'}:continue
        if 'both' in allowed and record['scope']=='arabian' and 'temperature' in direct:continue
        original=next((d for d in docs if record['anchor'] in d['text']),None)
        if not original:continue
        found.append((record,dict(original,evidence=[record['anchor']])))
    if not found:return body,hits
    if not hits:body=''
    elif len(found)>1 and all(k in body.lower() for k in ('upwelling','temperature','freshwater','season')):return body,hits
    if short and hits:return body,hits
    hits=list(hits)
    base=terms(body)
    for record,h in found[:1 if short else 3]:
        statement=record['finding']
        if base and len(terms(statement)-base)<3:continue
        if any(record['anchor'] in hit.get('evidence',[]) for hit in hits):continue
        hits.append(h)
        body=(body+'\n\n'+statement+f' [{len(hits)}]').strip()
    return body,hits


def order_findings(q,text,hits):
    """Lead with a self-contained answer, then group detail. Never move a dependent clause."""
    lines=[p.strip() for p in text.splitlines() if p.strip()]
    if len(lines)<3 or 'disagree' in text.lower():return text
    direct=q.split('\nPrevious')[0].lower()
    focus=terms(direct)
    basins=[r for r in ('bay of bengal','arabian sea') if r in direct or 'both seas' in direct]
    def priority(line):
        if not re.search(r'\[\d+\]',line) or re.match(r'(?i)^(?:this|that|these|those|they|it|however|therefore|in contrast|such|also|the authors|but|which)\b',line):return -1
        low=line.lower()
        return (len(focus&terms(line)) + 2*sum(r in low for r in basins)
                + 3*bool(re.search('warm|cool|temperature',direct) and re.search('warm|cool|temperature',low))
                + bool(re.search('because|thereby|limit|result|increase|reduce',low))
                - .02*len(line.split()))
    best=max(range(len(lines)),key=lambda i:priority(lines[i]))
    if best and priority(lines[best])>priority(lines[0])+1:lines.insert(0,lines.pop(best))
    return '\n\n'.join(lines)

