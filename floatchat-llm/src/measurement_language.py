"""Normalize measurement vocabulary without changing numbers or guessing short units."""
import re
from functools import lru_cache

WORDS = """temperature salinity dissolved oxygen nitrate chlorophyll backscatter
backscattering particle saturation conservative apparent utilization potential
density anomaly thermocline halocline pycnocline pressure depth arabian bengal
average median concentration""".split()
# These are real, distinct scientific terms, not misspellings.
PROTECTED = set("nitrite nitrites nitrated nitrogen nitrates nitride hydrate oxygenated "
                "depths pressures temperatures salinities concentrations dissolved dissolves "
                "dissolve mean media medium medical conservation".split())

def distance(a,b):
    """Edit distance including a swap of adjacent letters."""
    prev=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        row=[i]
        for j,y in enumerate(b,1):
            cost=min(prev[j]+1,row[-1]+1,prev[j-1]+(x!=y))
            if i>1 and j>1 and x==b[j-2] and y==a[i-2]:
                cost=min(cost,older[j-2]+1)
            row.append(cost)
        older,prev=prev,row
    return prev[-1]

@lru_cache(maxsize=2048)
def correct(word):
    if word in PROTECTED or word in WORDS or not 4<=len(word)<=16:return word
    choices=[]
    for target in WORDS:
        limit=2 if len(target)>=10 and word[:2]==target[:2] else 1
        if abs(len(target)-len(word))>limit:continue
        d=distance(word,target)
        if d<=limit:choices.append((d,target))
    choices.sort()
    if not choices or len(choices)>1 and choices[0][0]==choices[1][0]:return word
    return choices[0][1]

METRES=r'(?:m|mtrs?|mts|metres?|meters?|meteres?|meterrs?|metrs?|metters?|metars?|meeters?|mteres|metes)'
DBAR=r'(?:d\s*bars?|deci[ -]?bars?|dabr)'
LEVEL=r'(?:'+METRES+'|'+DBAR+r')\b(?![/⁻^])'

def measurement_text(s):
    s=s.replace('−','-').replace('’',"'")
    s=re.sub(r"^what's\b",'what is',s)
    s=re.sub(r'(?<![\d.])([1-9]),(\d{3})(?=\s*'+LEVEL+r')',r'\1\2',s)
    s=re.sub(r'(?<=\d)-(?='+LEVEL+r')',' ',s)
    s=re.sub(r'(?<![a-z])'+LEVEL,
             lambda m:' dbar' if m[0].startswith('d') else ' m',s)
    s=' '.join(s.split())
    # Interpret DO and AS only in measurement/region positions.
    s=re.sub(r'(^|(?:mean|median|average|compare|the|show|and|of|about) )do\b(?= (?:at |in |level|concentration|saturation|between |\d))',r'\1oxygen',s)
    s=re.sub(r'\b(in|for) (?:the )?as(?= at | in \d|$)',r'\1 arabian sea',s)
    s=re.sub(r'\bno[2₂]\b','nitrite',s)
    if re.search(r'\d',s) or len(s.split())<=8:
        s=re.sub(r'\b[a-z]+\b',lambda m:correct(m[0]),s)
    s=re.sub(r'(?<=\d) m below (?:the )?sea level\b',' m',s)
    s=re.sub(r'\b(?:no3|no₃|nitrates)\b','nitrate',s)
    s=re.sub(r'\b(?:psal|salinities)\b','salinity',s)
    s=re.sub(r'\b(?:chloro?phyll[ -]?a|chla|chl a)\b','chlorophyll-a',s)
    s=re.sub(r'\b(?:particulate |particle )?backscatter(?:ing)?\b(?! at 700)','bbp700',s)
    s=re.sub(r'\bsigma[ _-]?[0₀]\b','sigma0',s)
    s=re.sub(r'\b(?:the )?arabian sea\b','arabian sea',s)
    s=re.sub(r'\b(?:dissolved )?oxygen saturation\b','oxygen saturation',s)
    s=re.sub(r'\b(?:dissolved |dissolve )?o[2₂] saturation\b','oxygen saturation',s)
    s=re.sub(r'\b(?:dissolved oxygen|oxygen|salinity|temperature|chlorophyll-a|nitrate|ph|bbp700) (?:levels?|values?|concentrations?)\b',
             lambda m:m[0].rsplit(' ',1)[0],s)
    return s

def explicit_level(s):
    """Only validate a single, explicit center. Bands and thresholds have other semantics."""
    matches=re.findall(r'(?<![\w.])(\d+(?:\.\d+)?) (m|dbar)\b(?![/⁻^])',s)
    if len(matches)!=1 or not re.search(r'\bat (?:exactly )?\d+(?:\.\d+)? (m|dbar)\b',s):return
    if re.search(r'\b(?:between|from|through|range|upper|lower|top|bottom|within|above|below|deeper|shallower|every|intervals?)\b|±',s):return
    value,unit=matches[0]
    if 0<=float(value)<=2000:return ('depth' if unit=='m' else 'pressure',float(value))
