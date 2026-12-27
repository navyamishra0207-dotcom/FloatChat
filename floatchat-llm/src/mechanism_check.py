"""Check causal coverage separately from passage entailment."""
import re
def mechanisms(q):
    if not re.search(r'\b(why|how|explain|contribute|role|causes?|drives?)\b',q,re.I):return {}
    if not re.search(r'\b(oxygen|OMZs?|deoxygenation|hypoxia)\b',q,re.I):return {}
    # The prior question supplies the subject, not another list of obligations.
    q=q.split('\nPrevious')[0]
    required={}
    if re.search(r'respiration|remineralization|decomposition',q,re.I):
        required['oxygen consumption by respiration']=(r'respir|microb|decompos|remineral',r'consum|deplet|demand|use[sd]? |utili[sz]|remov|reduc|loss|draw.?down')
    if re.search(r'circulation|ventilat|replenish',q,re.I):
        required['oxygen supply by circulation']=(r'circulat|ventilat|advec|current|transport (?:of )?(?:oxygen|O2)|renewal',r'suppl|replenish|deliver|transport|advec|resuppl|renew|brings?|carr|exchange')
    return required

def covered(text,patterns):
    return all(re.search(p,text,re.I) for p in patterns) and bool(re.search(r'oxygen|O2|O₂',text,re.I))

def relevant(question,claim):
    required=mechanisms(question)
    if not required:return True
    if re.search(r'monsoon|season',question,re.I) and re.search(r'summer|winter|advec|season|monsoon|current|pumping',claim,re.I):
        return True
    if re.search('monsoon|wind|mixing|upwelling',question,re.I) and re.search('monsoon|wind|mixing|upwelling',claim,re.I):
        return True
    if re.search(r'in detail|detailed|in.depth',question,re.I) and re.search(r'sinking|remineral|upwell|stratif|mixing|ventilat|circulation|bloom|productivity|organic matter',claim,re.I):
        return True
    return any(covered(claim,p) for p in required.values()) or bool(re.search(r'(sluggish|weak|slow|poor|limited).{0,28}(ventilation|circulation)',claim,re.I) and re.search('oxygen',claim,re.I))

def complete(question,answer,hits):
    required=mechanisms(question)
    if not required:return answer,[]
    lines=[]
    for line in answer.splitlines():
        if not relevant(question,line):continue
        ids=re.findall(r'\[(\d+)\]',line)
        if ids and all(0<int(i)<=len(hits) and hits[int(i)-1].get('evidence') for i in ids):
            lines.append(line)
    gaps=[]
    for name,patterns in required.items():
        if any(covered(line,patterns) for line in lines):continue
        # Extract a full mechanism sentence only from a matching regional source.
        candidates=[]
        for i,h in enumerate(hits,1):
            if not h.get('url'):continue
            region=next((s for s in ('arabian sea','bay of bengal') if s in question.lower()),None)
            if region and region not in (h.get('source','').replace('-',' ')+' '+h['text']).lower():continue
            for sentence in re.split(r'(?<=[.!?])\s+|\bIntroduction\s+',h['text']):
                if not 12<=len(sentence.split())<=65 or not re.fullmatch(r'[A-Z][^!?]*\.',sentence):continue
                if not covered(sentence,patterns) or re.search(r'we (?:next|explore)|figure |forecast|scenario|projected|denitrification|holocene',sentence,re.I):continue
                score=sum(covered(sentence,p) for p in required.values())
                specificity=int(bool(re.search(r'microbial respiration|oxygen from the surface',sentence,re.I)))
                candidates.append((-score,-specificity,len(sentence),i,sentence))
        if candidates:
            _,_,_,i,sentence=min(candidates)
            hits[i-1].setdefault('evidence',[]).append(sentence)
            transport=re.search(r'(transport of oxygen from [^.,;]{5,100}) \(ventilation\)',sentence,re.I)
            if transport and 'supply' in name and any('respiration' in line.lower() for line in lines):
                lines.append(f'Ventilation is the “{transport[1]}”. [{i}]')
            else:lines.append(f'“{sentence}” [{i}]')
        else:gaps.append(name)
    # A global oxygen budget alone does not explain the regional deficit.
    region=next((s for s in ('arabian sea','bay of bengal') if s in question.lower()),None)
    if region and len(required)>1 and re.search(r'oxygen minimum|\bomz\b',question,re.I):
        regional=r'(?:weak|slow|sluggish|poor|limited)\s+(?:circulation|ventilation)'
        if not any(re.search(regional,line,re.I) for line in lines):
            for i,h in enumerate(hits,1):
                sentences=re.split(r'(?<=[.!?])\s+',h.get('text',''))
                sentences=[re.sub(r'^\d+\s+.{1,60}?oxygen minimum zone (?=The )','',s) for s in sentences]
                sentence=next((s for s in sentences
                    if h.get('url') and region in s.lower() and re.search(regional,s,re.I)
                    and re.search('oxygen minimum|OMZ',s,re.I) and re.search('remineral|respir',s,re.I)
                    and re.fullmatch(r'[A-Z].+\.',s) and len(s.split())<=65),None)
                if sentence:
                    h.setdefault('evidence',[]).append(sentence)
                    statement=sentence if h.get('source','').endswith('-summary.txt') else f'“{sentence}”'
                    lines.insert(0,f'{statement} [{i}]')
                    break
    used={int(i) for line in lines for i in re.findall(r'\[(\d+)\]',line)}
    for i,h in enumerate(hits,1):
        if i not in used:h.pop('evidence',None)
    return '\n\n'.join(lines),gaps
