"""Reproducible challenge cases. Topic anchors are checks, not proof of entailment."""
from collections import Counter
topics="""coastal upwelling|deeper
oxygen solubility and temperature|oxygen
ocean acidification|ph
carbonate shells and ocean acidification|shell
marine heatwaves|warm
tropical cyclone winds|water
wind mixing and surface cooling|mix
salinity and river runoff in the Bay of Bengal|salin
freshwater stratification in the Bay of Bengal|dens
the Arabian Sea oxygen minimum zone|oxygen
photosynthesis and oxygen in algae|oxygen
chlorophyll fluorescence quenching|fluorescence
aerobic remineralization of organic matter|nitrogen
Argo float buoyancy|oil
Argo sensor drift|drift
the thermocline|temperature
warm surface water and thermal stratification|dens
excess nutrients and algal blooms|oxygen
monsoon heat budgets|heat
the Bay of Bengal barrier layer|layer
Argo real-time sensor readings|argo
biogeochemical Argo measurements|argo
daylight photosynthesis and respiration|oxygen
Argo data modes|mode
the oxygen equilibrium when temperature rises|oxygen""".splitlines()
fields=dict(rain='rainfall',wind='wind speed',wind_u='eastward wind',wind_v='northward wind',latent='latent heat flux',sensible='sensible heat flux',oisst='daily SST')
def cases():
    out=[]
    def add(category,q,**kwargs):
        out.append(dict(id=len(out)+1,category=category,q=q,**kwargs))
    def sample(i,y=None):
        v=list(fields)[i%7]
        region=['Bay of Bengal','Arabian Sea'][i%2]
        year=y or 2005+(i*11+i//7)%21
        return dict(field=v,year=year,region=region)
    def ask(x,stat):
        return f"{stat} {fields[x['field']]} in the {x['region']} in {x['year']}"
    for i in range(100):
        x=sample(i)
        stat=['mean','maximum','median','minimum'][i//7%4]
        add('numeric',ask(x,stat),stat=stat,**x)
    for ix,line in enumerate(topics):
        topic,anchor=line.split('|')
        for prefix in ['What can you tell me about','Explain','Describe','Help me understand']:
            add('theory',prefix+' '+topic+'?',anchor=anchor)
        for prefix in ['Explain in detail the physical or biological processes behind','Walk me through the mechanisms and limitations of']:
            add('complex',prefix+' '+topic+'.',anchor=anchor)
        for j in [0,1]:
            x=sample(ix+30*j)
            add('combined',ask(x,'mean')+' and explain '+topic,anchor=anchor,stat='mean',**x)
        for prefix in ['Pls explain','Descrbe','Explain']:
            words=topic.split()
            k=max(range(len(words)),key=lambda i:len(words[i]))
            if prefix=='Explain' and len(words[k])>5:words[k]=words[k][:3]+words[k][4:]
            add('typo',prefix+' '+' '.join(words),anchor=anchor)
    for i in range(25):
        x=sample(i,2006+i%19)
        start=ask(x,'mean')
        add('followup','What about the previous year?',prior=start,stat='mean',**dict(x,year=x['year']-1))
        add('followup','And the other sea?',prior=start,stat='mean',**dict(x,region='Arabian Sea' if x['region']=='Bay of Bengal' else 'Bay of Bengal'))
        add('followup','Graph that',prior=start,stat='mean',**x)
        add('unsupported',ask(sample(i,2030+i),'mean'))
        add('uncertainty',ask(x,'mean')+' with uncertainty',stat='mean',**x)
    assert len(out)==500
    return out

