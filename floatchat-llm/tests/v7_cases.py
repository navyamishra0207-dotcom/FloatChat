"""V7 offline challenges. The expected series is independent of the planner."""
from collections import Counter
from v6_cases import topics,fields

def cases():
    out=[]
    def add(cat,q,**args):
        out.append(dict(category=cat,q=q,**args))
    def region(i):return ['Bay of Bengal','Arabian Sea'][i%2]
    def sample(i):
        return dict(field=list(fields)[i%7],year=2005+(5*i+i//7)%21,region=region(i),stat='mean')
    def ask(x):
        return f"{x['stat']} {fields[x['field']]} in the {x['region']} in {x['year']}"
    for i in range(75):
        x=sample(i)
        x['stat']=['mean','median','maximum','minimum','75th percentile','25th percentile','standard deviation'][i//7%7]
        add('numerical',ask(x),**x)
    for i in range(50):
        x=sample(i+13)
        x['stat']=['mean','median'][i//7%2]
        if i%3:
            x['region']='both seas'
            add('comparison','Compare '+ask(x),**x)
        else:
            add('comparison','Monthly '+ask(x),monthly=True,**x)
    for i,line in enumerate(topics):
        topic,anchor=line.split('|')
        for prefix in ['Can you describe ','Please explain ','Walk me through ']:
            add('theory',prefix+topic+' in simple terms.',anchor=anchor)
        for prefix in ['Explain in detail the causes and effects of ','How do scientists explain the mechanisms behind ']:
            add('complex',prefix+topic+'?',anchor=anchor)
        for j in range(2):
            x=sample(i+37*j)
            x['stat']=['mean','median'][j]
            add('combined',ask(x)+' and explain '+topic+' in simple words',anchor=anchor,**x)
        if i<20:
            for prefix in ['Plz explan ','Descrbe ']:
                add('spelling',prefix+topic+' briefly.',anchor=anchor)
            add('style',('Explain briefly ' if i%2 else 'Explain in detail ')+topic,anchor=anchor)
    for i in range(25):
        x=sample(i)
        x['year']=2007+i%18
        prior=ask(x)
        add('followup','And the previous year?',prior=prior,**dict(x,year=x['year']-1))
        add('followup','What about the other sea?',prior=prior,**dict(x,region=region(i+1)))
        add('followup','What about during the southwest monsoon?',prior=prior,months=[6,7,8,9],**x)
    for i in range(25):
        x=sample(i+3)
        add('graph',['Can you plot that?','Give me the graph for that','Chart those results','Show the previous graph','Visualize it'][i%5],prior=ask(x),**x)
    for i in range(20):
        x=sample(i+2)
        unsupported=[ask(dict(x,year=1990+i//4)),ask(x)+' at 2400 m',ask(x).replace(x['region'],'Pacific'),ask(x)+' at 45 dbar']
        add('unsupported',unsupported[i%4])
        add('uncertainty',ask(x)+' with uncertainty',**x)
    assert len(out)==500
    return out

