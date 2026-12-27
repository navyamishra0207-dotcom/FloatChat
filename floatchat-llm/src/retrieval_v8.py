"""Local parent retrieval. Enable only with an evaluated, matching index."""
import hashlib,sqlite3
from contextlib import closing
from functools import lru_cache
from pathlib import Path
import numpy as np

@lru_cache(maxsize=1)
def load(path,stamp,version):
    dbpath=path.with_name('v8_windows.db')
    with closing(sqlite3.connect(dbpath.as_uri()+'?mode=ro',uri=True)) as db:
        if db.execute('select version from meta').fetchone()[0]!=hashlib.sha256(path.read_bytes()).hexdigest():
            raise ValueError('Window index is stale')
        with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as source:
            n=source.execute('select count(*) from docs').fetchone()[0]
        if db.execute('select count(distinct parent) from child').fetchone()[0]!=n:
            raise ValueError('Incomplete window index')
        pairs=db.execute('select parent,vector from child order by parent,start').fetchall()
        return np.array([p-1 for p,_ in pairs]),np.frombuffer(b''.join(v for _,v in pairs),dtype=np.float32).reshape(-1,384),n

def similarities(path,query):
    labels,vectors,n=load(path,path.stat().st_mtime_ns,path.with_name('v8_windows.db').stat().st_mtime_ns)
    scores=np.full(n,-1.,dtype=np.float32)
    np.maximum.at(scores,labels,vectors@query)
    return scores

def mode(path):
    import os
    if path.name!='search.db':return False
    return os.environ.get('FLOATCHAT_WINDOWS','0')=='1' and path.with_name('v8_windows.db').is_file()


def method_passages(question):
    """Search short attributed method notes. Distinguish them from verbatim original papers."""
    import re,json
    path=Path(__file__).resolve().parents[1]/'knowledge_base'/'v9_methods.json'
    if not path.is_file():return []
    passages=[]
    direct=question.split('\nPrevious')[0]
    for title,url,body,topics in json.loads(path.read_text(encoding='utf-8-sig')):
        if not all(re.search(pattern,question,re.I) for pattern in topics):continue
        if not any(re.search(pattern,direct,re.I) for pattern in topics) and not re.search(r'\b(which|this|that|those|them|it|ones|values)\b',direct,re.I):continue
        if any(sea in question.lower() and sea not in body.lower() for sea in ('bay of bengal','arabian sea')):continue
        passages.append(dict(source='v9_methods/'+title+'-summary.txt',url=url,text=body,page=None))
    return passages

def mechanism_review(topic,answer,hits):
    """For a requested concept, recover a definition if the answer merely names it."""
    import re
    from rag import INDEX,STOP
    from science_language import _notes
    if not INDEX.exists() or any(h.get('conflict') for h in hits):return answer,hits
    direct=topic.split('\nPrevious')[0]
    terms={w.rstrip('s') for w in re.findall(r'[a-z]{4,}',direct.lower()) if w not in STOP}
    terms-=set('detail please explain simple brief only mechanism words provide effect'.split())
    if not terms or len(terms)>4:return answer,hits
    candidates=[]
    for source,text,url,page in _notes(INDEX,INDEX.stat().st_mtime_ns):
        title=set(re.findall('[a-z]{4,}',source.lower()))
        if not terms<=title or not url:continue
        if any(sea in text.lower() and sea not in topic.lower() for sea in ['arabian sea','bay of bengal']):continue
        if len(text.split())>100:continue
        candidates.append((len(title),source,text,url,page))
    if not candidates:return answer,hits
    _,source,text,url,page=min(candidates)
    body=answer.lower()
    # Preserve a substantive explanation. A very short contextual statement alone is insufficient.
    if len(body.split())>=25 and all(t in body for t in terms) and re.search(r'\b(?:because|can|causes?|helps?|limits?|reduces?|increase[sd]?|decrease[sd]?|when|where|resists?|moves?|rises?|leads?|drives?|prevent[sd]?)\b',body):
        return answer,hits
    text=re.sub(r'\s*Source summary based on .*$','',text).strip()
    original=next(b for s,b,_,_ in _notes(INDEX,INDEX.stat().st_mtime_ns) if s==source)
    if text not in original:return answer,hits
    return text+' [1]',[dict(source=source,url=url,page=page,text=original,evidence=[text])]

def check_topics(question,text,hits):
    """Look for unanswered concept pairs across the whole answer, including follow-up context."""
    import re,json
    if any(h.get('conflict') for h in hits) or 'disagree' in text.lower():return text,hits
    candidate=method_passages(question)
    if not candidate:return text,hits
    path=Path(__file__).resolve().parents[1]/'knowledge_base'/'v9_methods.json'
    methods=json.loads(path.read_text(encoding='utf-8-sig'))
    candidates=[]
    for h in candidate:
        tags=next(tags for _,url,b,tags in methods if b==h['text'])
        score=sum(bool(re.search(t,text,re.I)) for t in tags)
        if 'percent' in h['text'].lower() and 'percent' not in text.lower() and 'saturation' in question.lower():score-=1
        if score<len(tags):candidates.append((len(tags)-score,len(tags),h))
    if not candidates:return text,hits
    # If the draft never connects the requested concepts, use the full attributed summary.
    # Only use a note if it also relates to the new turn, never just to its history.
    for _,_,h in sorted(candidates,key=lambda x:x[:2],reverse=True):
        direct=question.split('\nPrevious')[0].lower()
        stop=set('how what when does have could should would this that these explain with from there their about only same affect change different between terms first differences topic explain plain words more stronger simple briefly below'.split())
        def roots(s):return {w[:5] for w in re.findall('[a-z]{4,}',s.lower()) if w not in stop}
        if not roots(direct)&roots(h['text']):continue
        note=dict(h,evidence=[h['text']])
        if ('\nPrevious' in question and roots(direct)&roots(h['text'])) or not hits or not re.search(r'\[\d+\]',text) or not (roots(direct)&roots(text)):
            return h['text']+' [1]',[note]
        if len(hits)<16 and all(x.get('url')!=h['url'] for x in hits):
            return text+'\n\n'+h['text']+f' [{len(hits)+1}]',hits+[note]
    return text,hits
