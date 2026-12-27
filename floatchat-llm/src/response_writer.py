"""Format verified values and cited text. No generative post-edit of calculations."""
import re
from urllib.parse import urlsplit
from functools import lru_cache
from pathlib import Path
import json
from analytics import NAMES

def numeric_table(t,o,line,policy):
    from assistant_engine import fmt,label
    rows=o['rows']
    metric=t['statistic']
    if 'sensitivity' in o and len(o['sensitivity']['regions'])==2 and not o['sensitivity']['common_months']:return line
    if t['kind'] not in ('summary','rank') or t['transform']!='none' or not rows:return line
    if not all(r.get(metric) is not None and r['count'] for r in rows):return line
    if not policy.table or len(rows)>24:return line
    if len(rows)==1 and policy.intent=='combined' and not t['group_by']:return line
    title={'std':'Sample standard deviation','iqr':'Interquartile range','p25':'25th percentile',
           'p75':'75th percentile','percentile':f"{t.get('percentile')} percentile"}.get(metric,metric.replace('_',' ').capitalize())
    unit='' if metric in ('count','floats','profiles','months_observed') else o['unit']
    name=NAMES[o['variable']]
    column=title+' · '+name+(f' ({unit})' if unit else '')
    axis=', '.join(k.replace('_',' ').capitalize() for k in t['group_by']) or 'Region'
    data=[f'| {axis} | {column} |','|---|---:|']
    for r in rows:
        field=label(r,t) if t['group_by'] else ', '.join(t['regions']) or 'Both regions pooled'
        data.append(f"| {field} | {fmt(r[metric])} |")
    lead=line
    if t['group_by']==['region'] and len(rows)==2 and metric in ('mean','median'):
        if o.get('common_months')==0:return line+'\n\n'+'\n'.join(data)
        gap=abs(rows[0][metric]-rows[1][metric])
        data.append(f"| **Absolute difference** | **{fmt(gap)}** |")
        from decimal import Decimal
        shown=lambda x:Decimal(fmt(x).replace(',',''))
        if abs(shown(rows[0][metric])-shown(rows[1][metric]))!=shown(gap):
            data.append('\n_Difference calculated before rounding._')
        if line.startswith('With ') and 'sample means were' in line:
            method=t.get('weighting','reading')
            basis={'reading':'each reading','profile':'each profile','month':'each sampled month','float':'each float'}
            basis_text='After weighting sampled cells by area' if method=='grid' else 'With equal weight given to '+basis.get(method,method)
            if not gap or shown(rows[0][metric])==shown(rows[1][metric]):
                lead=f'{basis_text}, the two sample means match at the precision shown.'
            else:
                top=max(rows,key=lambda r:r[metric])
                lead=f"{basis_text}, the mean {name} was **{fmt(gap)}{(' '+unit) if unit else ''} higher in the {label(top,t)}**."
        else:
            lead=line.split('\n\n- ')[0] if not line.startswith('- ') else ''
    return '\n\n'.join(filter(None,[lead,'\n'.join(data)]))

@lru_cache(maxsize=2)
def papers(path,version):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def reference(h):
    path=Path(__file__).resolve().parents[1]/'knowledge_base'/'papers.json'
    meta=papers(path,path.stat().st_mtime_ns).get(h['source'],{}) if path.exists() else {}
    if h.get('source','').startswith('v10/'):
        meta=dict(title=h.get('title'),doi=h.get('doi'),authors=h.get('author'))
    url=meta.get('doi') or h['url']
    if url.startswith('10.'):url='https://doi.org/'+url
    if not url.startswith('https://'):url=h['url']
    host=urlsplit(h['url']).hostname or ''
    title=meta.get('title') or h['source'].split('/')[-1].rsplit('.',1)[0].removesuffix('-summary').replace('-',' ').replace('_',' ')
    title=re.sub(r'[\[\]\n]',' ',title)
    authors=meta.get('authors')
    if isinstance(authors,list) and all(isinstance(x,str) for x in authors):authors=', '.join(authors)
    byline=' · '.join(str(x) for x in [authors if isinstance(authors,str) else None,meta.get('journal') or host.removeprefix('www.'),meta.get('year'),
            'p. '+str(h['page']) if h.get('page') else None,'reference note' if h['source'].endswith('-summary.txt') else None] if x)
    return f'[{title}](<{url}>) · {byline}'

SECTIONS=[
 ('Sensor accuracy and quality control',r'quality control|adjusted_|drift|calibrat|uncertain|sensor'),
 ('Layer boundaries',r'barrier layer|isothermal'),
 ('Heat exchange',r'heat removal|heat budget|flux|heat exchange'),
 ('Freshwater and density',r'freshwater|runoff|river|salinity|rainfall'),
 ('Vertical structure',r'barrier layer|mixed layer|thermocline|stratif|density'),
 ('Wind and mixing',r'upwelling|wind|mixing|entrain'),
 ('Oxygen consumption',r'respir|remineral|decompos'),
 ('Oxygen supply',r'ventilation|oxygen supply|oxygen transport'),
 ('Ocean circulation',r'circulat|advection|current'),
 ('Biological processes',r'phytoplankton|photosynth|nutrient|algae|chlorophyll'),
 ('Heat exchange',r'evapora|flux|heating|cooling'),
 ('Measurement limits',r'error'),
 ('Seasonal differences',r'season|monsoon|winter|summer')]

def bibliography(refs):
    # Keep page/quote identifiers distinct, with one publication link per URL.
    grouped={}
    for n,h in enumerate(refs,1):
        link=reference(h)
        url=link.partition('](<')[2].partition('>)')[0]
        from synthesis_v11 import publication
        grouped.setdefault((publication(url),h['source'].endswith('-summary.txt')),[]).append((n,link,h))
    rendered=[]
    for group in grouped.values():
        ids=' '.join(f'[{n}]' for n,_,_ in group)
        _,link,first=group[0]
        if len(group)>1:
            pages=[str(h['page']) for _,_,h in group if h.get('page')]
            if pages:
                link=re.sub(r' · p\. \d+','',link)+' · pp. '+', '.join(dict.fromkeys(pages))
            elif all(h['source'].endswith('-summary.txt') for _,_,h in group):
                labels=' / '.join(dict.fromkeys(x.partition('](<')[0][1:] for _,x,_ in group))
                link='['+labels+'](<'+link.partition('](<')[2]
        rendered.append(ids+' '+link)
    return '  \n'.join(rendered)

def scientific(body,hits,policy):
    """Check every displayed reference, merge duplicates, retain limitations."""
    if not hits:return body,[]
    lines=[];seen=set();refs=[];links={}
    def cite(m):
        n=int(m[1])
        if not 1<=n<=len(hits):raise ValueError
        h=hits[n-1]
        if not (h.get('source') and h.get('url','').startswith('https://') and h.get('evidence')):raise ValueError
        passage=' '.join(h.get('text','').split())
        if not all(q and ' '.join(q.split()) in passage for q in h['evidence']):raise ValueError
        if n not in links:
            refs.append(h)
            links[n]=len(refs)
        return f'[{links[n]}]'
    try:
        for line in body.splitlines():
            line=re.sub(r'^From the (?:local reference|research) library — ','',line.strip())
            if not line or 'claims were withheld' in line:continue
            line=re.sub(r'(?i)^.{1,55} definition\.\s+(?=[A-Z])','',line)
            line=re.sub(r' Source summary based on [^[]+(?=\[\d+\])',' ',line)
            if line.startswith('Insufficient verified coverage for '):
                line=line.replace('Insufficient verified coverage for ','I found too little evidence to explain ')
            if not re.search(r'\[\d+\]',line) and not re.search(r'(?i)too little|insufficient|could not|couldn.t|disagree|uncertain|limited evidence|lack of|not enough|no verified|cannot verify|could only|does not cover|conflict',line):
                continue
            key=re.sub(r'\[\d+\]','',line).lower().strip()
            if key in seen:continue
            words=set(re.findall(r'[a-z]{4,}',key))
            if len(words)>=5 and not re.search(r'\d|\b(?:no|not|never)\b',key) and any(len(words & old)/len(words | old)>.8 for prior in seen if not re.search(r'\d|\b(?:no|not|never)\b',prior) and (old:=set(re.findall(r'[a-z]{4,}',prior)))):continue
            seen.add(key)
            lines.append(re.sub(r'\[(\d+)\]',cite,line))
    except (ValueError,TypeError,AttributeError,KeyError):
        return 'I couldn’t confirm the supporting passages for this explanation.',[]
    if not refs:return 'I couldn’t verify this explanation in the research library.',[]
    if policy.depth=='brief' and len(lines)>1 and not any(re.search('too little evidence|disagree|uncertain|limitation',s,re.I) for s in lines):
        lines=lines[:1]
        refs=refs[:max(map(int,re.findall(r'\[(\d+)\]',lines[0])),default=0)]
    if policy.depth in ('explain','detailed') and len(lines)>2:
        # Merge contiguous short claims with the same topic. Preserve each citation marker.
        merged=[]
        section=None
        for line in lines:
            facet=next((name for name,pattern in SECTIONS if re.search(pattern,line,re.I)),None)
            if merged and facet and section==facet and len(merged[-1].split())+len(line.split())<=82 and not line.startswith('“'):
                merged[-1]+=' '+line
            else:merged.append(line)
            section=facet
        lines=merged
    if policy.depth in ('explain','detailed') and len(lines)>=4:
        headings=set()
        for i in range(1,len(lines)):
            if not re.search(r'\[\d+\]',lines[i]):continue
            heading=next((name for name,pattern in SECTIONS if re.search(pattern,lines[i],re.I)),None)
            if heading and heading not in headings:
                headings.add(heading)
                lines[i]=f'### {len(headings)}. {heading}\n\n'+lines[i]
    if refs:
        lines.append(('**Scientific references**\n\n' if len(refs)>1 else '')+
                     bibliography(refs))
    return '\n\n'.join(lines),refs

def observation_context(results):
    rows=results[0]['outputs'][0]['rows']
    if len(rows)!=2 or any(x['count']!=2557 for x in rows):
        return 'Daily coverage is incomplete. Interpret these estimates cautiously.'
    return ('**Surface observations**\n\nI used daily NOAA sea surface temperatures for the default 2019–2025 period '
            'to compare the surface across the same days in both seas. The averages cannot establish the cause or describe every season.')

