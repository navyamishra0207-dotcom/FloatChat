"""Sampling sensitivity and pointwise cluster-bootstrap intervals for regional means."""
import re
import numpy as np
from analytics import SURFACE,observation_paths,NAMES,Task,Plan,DIAGNOSTICS,ROOT,sql_filter,region_name

REQUEST=r'\b(?:uncertainty|confidence intervals?|significant|significance|sensitive to sampling|sampling bias|equal(?:ly)? weight(?:ed)?|float.weighted|sampling uneven|uneven sampling|reliable|robust|bootstrap)\b'

def wants_review(q):
    return bool(re.search(REQUEST,q,re.I)) and not re.search(r'by year|across years|yearly|annual|trend',q,re.I)

def plan_review(question,history,window):
    from planner import local,normalize
    s=normalize(question)
    if not wants_review(s):return
    if re.search(r'\b(?:what is|define|explain how|why does|why is)\b',s) and not re.search(r'\d (m|dbar)\b|this|that|these|those',s):return
    if re.search(r'(?<!\d)(?!95%)\d+(?:\.\d+)?%',s):
        return Plan(message='The float bootstrap supports 95% intervals. Would you like that level?')
    base=re.split(r'\s+(?:with|and (?:show|include|give|check|estimate|report))\s+(?=.*'+REQUEST+r')',s,maxsplit=1)[0]
    if base!=s and not re.search(r'\d (?:m|dbar)\b|\b20\d\d\b',s[len(base):]):
        p=local(base,history,window)
        if p and p.tasks:return p
    if not history or re.search(r'\d (?:m|dbar)\b|\b20\d\d\b',s):return
    if re.search(r'\b(?:temperature|salinity|nitrate|oxygen|ph|chlorophyll|pressure|depth|in the bay|in the arabian)\b',s):return
    prior=history[-1]['plan'] if history[-1]['plan'].get('tasks') else None
    if prior:return Plan(tasks=prior['tasks'])

def summarize(clusters):
    """Stratify by basin membership so a shared platform keeps one weight in both."""
    regions=sorted({r for r,_,_,_ in clusters})
    platforms=sorted({p for _,p,_,_ in clusters})
    index={p:i for i,p in enumerate(platforms)}
    n=np.zeros((len(platforms),len(regions)))
    total=np.zeros_like(n)
    for r,p,count,amount in clusters:
        i,j=index[p],regions.index(r)
        n[i,j],total[i,j]=count,amount
    rng=np.random.default_rng(428)
    weights=np.zeros((2000,len(platforms)))
    for mask in np.unique(n>0,axis=0):
        group=np.flatnonzero(np.all((n>0)==mask,axis=1))
        size=len(group)
        weights[:,group]=rng.multinomial(size,np.full(size,1/size),size=2000)
    replicates=(weights@total)/(weights@n)
    def interval(values):
        return np.quantile(values,[.025,.975]).tolist()
    stats={}
    for j,r in enumerate(regions):
        keep=n[:,j]>0
        k=int(keep.sum())
        stats[r]=dict(floats=k,count=int(n[:,j].sum()),largest_share=float(n[:,j].max()/n[:,j].sum()),
                      mean=float(total[:,j].sum()/n[:,j].sum()),
                      float_mean=float(np.mean(total[keep,j]/n[keep,j])),
                      interval=interval(replicates[:,j]) if k>=10 else None)
    gap=None
    if len(regions)==2 and all(x['interval'] for x in stats.values()):
        gap=interval(replicates[:,0]-replicates[:,1])
    return dict(regions=stats,gap=gap,replicates=2000,seed=428)

def review(results):
    import duckdb
    from assistant_engine import fmt
    unsupported='Float-based uncertainty is available for one Argo measurement at a time. Ask for a mean in one sea or compare both seas.'
    if len(results)!=1:return unsupported
    item=results[0]
    t=Task.model_validate(item['plan'])
    if set(t.variables)&SURFACE:
        return 'These are gridded regional estimates. Float resampling cannot measure their uncertainty. The product error fields are not included.'
    if (t.kind!='summary' or t.statistic!='mean' or t.transform!='none' or len(t.variables)!=1
            or t.group_by not in ([],['region']) or (not t.group_by and len(t.regions)!=1)
            or t.variables[0] in DIAGNOSTICS|SURFACE):return unsupported
    o=item['outputs'][0]
    if not o['rows'] or not o['rows'][0]['count']:return 'No qualifying samples for uncertainty analysis.'
    v=t.variables[0]
    table,where,args=sql_filter(t,[v])
    file=ROOT/(table+('_checked' if table in ('prof','Sprof') else '')+'.parquet')
    with duckdb.connect(config={'threads':3}) as db:
        db.execute("SET TimeZone='UTC'")
        db.read_parquet(observation_paths(file,t)).create_view('samples')
        clusters=db.execute(f'SELECT region,platform,count(*),sum({v}::DOUBLE) FROM samples WHERE {where} GROUP BY 1,2 ORDER BY 1,2',args).fetchall()
    audit=summarize(clusters)
    unit=(' '+o['unit']).rstrip()
    lines=[]
    for r,x in audit['regions'].items():
        row=next(y for y in o['rows'] if y.get('region',r)==r)
        if row['count']!=x['count'] or not np.isclose(x['mean'],row['mean']):raise ValueError('Sampling filters disagree')
        ci=x['interval']
        detail=(f"Approximate 95% interval **{fmt(ci[0])} to {fmt(ci[1])}{unit}**." if ci else
                "Interval withheld because fewer than 10 floats contributed.")
        lines.append(f"**{region_name(r)}** · {x['count']:,} readings across {x['floats']} floats. "
                     f"One float supplied {x['largest_share']:.1%} of the readings. "
                     f"Weighting floats equally gives **{fmt(x['float_mean'])}{unit}**. {detail}")
    if audit['gap']:
        lo,hi=audit['gap']
        lines.insert(0,f"The approximate 95% interval for the mean difference (Arabian Sea minus Bay of Bengal) is **{fmt(lo)} to {fmt(hi)}{unit}**. "
                     +('It includes zero, so the direction is uncertain.' if lo<=0<=hi else 'It excludes zero under this sampling model.'))
    if len(audit['regions'])==2:
        a,b=audit['regions'].values()
        if (a['mean']-b['mean'])*(a['float_mean']-b['float_mean'])<0:
            lines.insert(0,'The regional ordering reverses when each float gets equal weight. The conclusion is sensitive to sampling.')
    lines.append('The [cluster bootstrap](https://pmc.ncbi.nlm.nih.gov/articles/PMC5965657/) resamples whole floats 2,000 times. '
                 'It assumes independent floats. Uneven geographic and seasonal coverage can still bias the result.')
    o['sampling']=audit
    return '\n\n'.join(lines)

def exploration(question,item):
    from assistant_engine import fmt
    out=item['outputs'][0]
    high=bool(re.search(r'\b(?:high|highest|rich|elevated|abundant)\b',question,re.I))
    direction='highest' if high else 'lowest'
    lines=[]
    for region in sorted({x['region'] for x in out['rows']}):
        samples=[x for x in out['rows'] if x['region']==region and x['floats']>=3]
        if not samples:
            lines.append(f'No band in the {region_name(region)} had at least three floats.')
            continue
        r=(max if high else min)(samples,key=lambda x:x['median'])
        z=r['depth_band']
        lines.append(f"**{region_name(region)} · {z:g}–{z+50:g} m** had the {direction} median {NAMES[out['variable']]} "
                     f"({fmt(r['median'])} {out['unit']}) across {r['count']:,} readings from {r['floats']} floats.")
    if not lines:return 'No qualifying samples for this exploration.'
    return '\n\n'.join(lines+['These are starting points for investigation. I screened 50 m bands with at least three floats per region. Coverage varies, and these medians alone cannot establish biological risk.'])
