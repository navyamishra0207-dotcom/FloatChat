"""Recover missing explanatory links from intact, attributed local reference notes."""
import re
from evidence_plan import plan_evidence

def facets(question):
    s=question.split('\nPrevious')[0].lower()
    if plan_evidence(s).mode not in ('explain','detailed'):return []
    if re.search(r'\b(predict|forecast|future|mars|pacific|atlantic|arctic)\b',s):return []
    asks=[]
    both='bay of bengal' in s and 'arabian sea' in s
    thermal=re.search('temperatur|warm|cool|heat',s)
    fresh=re.search('fresh|rain|salin|river',s)
    structure=re.search('isothermal|mixed layer|barrier layer|stratif',s)
    if both and thermal:
        asks.append(('regional heat exchange',r'heat removal|heat budget|heat loss|heat exchange',('monsoon','heat','wind','mixing','arabian sea','bay of bengal')))
    if fresh and (thermal or structure) and ('bay of bengal' in s or 'arabian sea' not in s):
        asks.append(('density and mixing',r'(?:dens|buoyan).{0,180}mixing',('rain','freshwater','dense','mixing')))
    if 'isothermal' in s or 'barrier layer' in s or (fresh and both and thermal):
        asks.append(('layer boundaries',r'isothermal|barrier layer|nearly uniform temperature',('isothermal','mixed layer','salinity')))
    if 'oxygen' in s and re.search('respir|decompos|microb',s):
        asks.append(('respiration',r'respir|decompos|remineral',('oxygen','respiration','organic matter')))
    if re.search('upwelling|upwell',s):
        asks.append(('upwelling',r'upwell|deeper water rises',('upwelling','wind','deeper water')))
    if re.search('wind',s) and re.search('average|magnitude|vector',s):
        asks.append(('wind direction and averaging',r'cancel|opposing|opposite',('scalar','vector','cancel')))
    if 'drift' in s and re.search('trend|bias|error',s):
        asks.append(('changes in instrument response',r'over time|gradual|incremental|stays constant',('instrument','over time','drift')))
    if 'oxygen' in s and 'monsoon' in s:
        asks.append(('monsoon influence on oxygen',r'(?:monsoon|seasonal wind|monsoonal)',('oxygen','monsoon','transport')))
    if both and thermal and 'rain' in s:
        asks.append(('seasonal cooling in the Arabian Sea',r'(?:upwell|entrainment|cooling|heat loss).{0,160}arabian sea|arabian sea.{0,150}(?:upwell|entrainment|cooling|heat loss)',('upwelling','arabian sea','cool')))
    return asks

def supplement(q,text,hits):
    if not hits or any(h.get('conflict') for h in hits) or 'disagree' in text:return text,hits
    from rag import INDEX
    from science_language import _notes
    asks=facets(q)
    if not asks or not INDEX.exists():return text,hits
    hits=list(hits)
    for name,pattern,terms in asks:
        if re.search(pattern,text,re.I|re.S):continue
        for source,body,url,page in _notes(INDEX,INDEX.stat().st_mtime_ns):
            low=body.lower()
            if not all(term in low for term in terms):continue
            if 'bay of bengal' in low and 'bay of bengal' not in q.lower() and 'arabian sea' in q.lower():continue
            if 'arabian sea' in low and 'bay of bengal' not in low and 'arabian sea' not in q.lower() and 'bay of bengal' in q.lower():continue
            same=next((j for j,h in enumerate(hits,1) if h['source']==source),None)
            if same:
                # Preserve verified context by replacing a short paraphrase with
                # the complete attributed note instead of repeating both.
                previous=text.splitlines()
                k=next((i for i,line in enumerate(previous) if line.endswith(f'[{same}]') and line.count('[')==1),None)
                if k is not None and len(body.split())<=85:
                    previous[k]=f'{body} [{same}]'
                    hits[same-1]=dict(source=source,page=page,url=url,text=body,evidence=[body])
                    text='\n'.join(previous)
                break
            hits.append(dict(source=source,page=page,url=url,text=body,evidence=[body]))
            text+=f'\n\n{body} [{len(hits)}]'
            break
    gaps=[name for name,pattern,_ in asks if not re.search(pattern,text,re.I|re.S)]
    if gaps:text+='\n\nI found too little evidence to explain '+', '.join(gaps)+' for this setting.'
    return text,hits



def linked_passages(question,limit=3):
    """Require multiple mechanisms in one indexed chunk, with matching regional scope."""
    from contextlib import closing
    import sqlite3
    from rag import INDEX
    from research import clean_passage
    if not INDEX.exists():return []
    wanted=facets(question)
    if not wanted:return []
    regions=[r for r in ('arabian sea','bay of bengal') if r in question.lower()]
    result=[]
    with closing(sqlite3.connect(INDEX.as_uri()+'?mode=ro',uri=True)) as db:
        for _,_,terms in wanted:
            # All query tokens come from the local facet dictionary.
            expansions={'transport':['advection','pumping','transport','current'],'rain':['rain','precipitation'],'mixing':['mixing','entrainment']}
            search=' AND '.join('('+' OR '.join('"'+token+'"*' for token in expansions.get(term,[term]))+')' for term in terms)
            options=[]
            for body,source,page,url in db.execute("select body,source,page,url from docs where docs match ? and page is not null order by rank limit 40",(search,)):
                txt=clean_passage(body)
                if not txt or not url or not url.startswith('https://'):continue
                scope=(source.replace('-',' ')+' '+txt).lower()
                if regions and not any(r in scope for r in regions):continue
                if re.search('could not be verified|unverified hypothesis|bibliography',txt,re.I):continue
                proximity=max(sum(any(t in line.lower() for t in expansions.get(term,[term])) for term in terms) for line in re.split(r'(?<=[.!?])\s+',txt))
                score=(proximity,sum(r in source.lower().replace('-',' ') for r in regions),int(page==1),int('summer' in txt and 'winter' in txt))
                options.append((score,dict(text=txt,source=source,page=page,url=url)))
            if options:
                best=max(options,key=lambda x:x[0])[1]
                if best not in result:result.append(best)
            if len(result)==limit:break
    return result
