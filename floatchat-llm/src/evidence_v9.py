"""Re-rank the fused lexical/semantic pool and record exactly where a cited span came from."""
import re,hashlib,sqlite3
from contextlib import closing
from functools import lru_cache
from pathlib import Path
import json

def tokens(text):
    from rag import STOP
    return [t.rstrip('s') for t in re.findall('[a-z0-9]{3,}',text.lower()) if t not in STOP]

from timing_v10 import timed
@timed('rerank')
def boost(db,scores,question):
    terms=tokens(question)
    anchors=set(terms)
    pairs=set(zip(terms,terms[1:]))
    if not anchors:return
    for key in scores:
        body,source=db.execute('select body,source from docs where rowid=?',(key,)).fetchone()
        words=tokens(body)
        matched=len(anchors.intersection(words))/len(anchors)
        adjacent=len(pairs.intersection(zip(words,words[1:])))/max(1,len(pairs))
        title=len(anchors.intersection(tokens(Path(source).stem)))/len(anchors)
        scores[key]*=1+.65*matched+.35*adjacent+.5*title+.15*source.startswith('research_papers/')

def clean(s):
    return ' '.join(s.split()).casefold()

@lru_cache(maxsize=256)
def originals(path,version,source,page):
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as db:
        return db.execute('select rowid,body from docs where source=? and page is ?',(source,page)).fetchall()

def trace(response):
    from rag import INDEX
    for i,h in enumerate(response.get('sources',[]),1):
        source=h.get('source','')
        note=source.endswith('-summary.txt')
        refs=[]
        if INDEX.exists() and not note:
            refs=originals(INDEX,INDEX.stat().st_mtime_ns,source,h.get('page'))
        spans=[]
        for quote in h.get('evidence',[]):
            if not clean(quote):continue
            match=next(((n,body) for n,body in refs if clean(quote) in clean(body)),None)
            spans.append(dict(quote=quote,kind='summary' if note else 'indexed passage' if match else 'passage only',
                index_row=match[0] if match else None,sha256=hashlib.sha256(quote.encode()).hexdigest()))
        h['spans']=spans
        h['claims']=[x.strip() for x in response['answer'].split('**Scientific references**')[0].splitlines()
                     if f'[{i}]' in x and not x.startswith('[')]
    return response

def recover_facets(question,text,hits):
    """Use curated paper findings only if every anchor still occurs in one indexed passage."""
    from rag import INDEX
    if not INDEX.exists() or any(h.get('conflict') for h in hits) or 'disagree' in text:return text,hits
    direct=question.split('\nPrevious')[0]
    direct=re.sub(r'\b\d+(?:\.\d+)?\s*(?:m|dbar|meters?|metres?)\b','',direct,flags=re.I)
    if re.search(r'\d|predict|forecast|prove (?:the )?cause',direct,re.I):return text,hits
    catalog=INDEX.parent.parent/'knowledge_base'/'v9_paper_facets.json'
    for entry in json.loads(catalog.read_text(encoding='utf-8-sig')):
        if re.search(r'\b(?:atlantic|pacific|arctic|southern ocean)\b',direct,re.I):continue
        if 'arabian sea' in direct.lower() and 'arabian sea' not in entry['finding'].lower() and 'bay of bengal' not in direct.lower():continue
        if not all(re.search(p,direct,re.I) for p in entry['concepts']):continue
        if all(re.search(p,text,re.I) for p in entry['required']) and any(h['source'].startswith('research_papers/') for h in hits):continue
        with closing(sqlite3.connect(INDEX.as_uri()+'?mode=ro',uri=True)) as db:
            passages=db.execute('select body,source from docs where url=? and page=?',(entry['url'],entry['page'])).fetchall()
        for body,source in passages:
            if not all(span in body for span in entry['support']):continue
            if not hits:text=''
            hits=list(hits)+[dict(source=source,page=entry['page'],url=entry['url'],text=body,evidence=entry['support'])]
            text=(text+'\n\n'+entry['finding']+f' [{len(hits)}]').strip()
            break
    return text,hits
