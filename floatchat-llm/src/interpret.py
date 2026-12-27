"""Post-calculation checks and interpretation of annual, observation-weighted data."""
import numpy as np
from analytics import SURFACE,GRID,NAMES,DIAGNOSTICS,DERIVED
def interpret(task,o):
    import scipy.stats as ss
    rows=o['rows'];op=task['transform'];key=task['statistic']
    valid=[r for r in rows if r[key] is not None]
    v=o['variable'];name=NAMES[v];unit=o['unit'] if key not in ('count','profiles','floats') else ''
    if len(valid)<2:return 'At least two sampled years are needed for that comparison.'
    x=np.array([r['year'] for r in valid]);y=np.array([r[key] for r in valid])
    title=f"{key} {name}"
    info=o['analysis']=dict(method=op,statistic=key,years=x.tolist())
    a=int(task.get('start','2019')[:4]);b=int(task.get('end','2025')[:4])
    if op in ('difference','percent'):
        if x[0]!=a or x[-1]!=b:return 'An endpoint year is missing. The change cannot be estimated.'
        change=float(y[-1]-y[0])
        if op=='percent':
            if y[0]==0:return 'Percentage change is undefined because the starting value is zero.'
            change=change/y[0]*100
        info['change']=float(change)
        text=f"The {title} changed by **{change:+.4g} {'%' if op=='percent' else unit}**, from {y[0]:.5g} {unit} in {a} to {y[-1]:.5g} {unit} in {b}."
    elif op=='trend':
        if len(y)<3:return 'At least three annual estimates are needed for a trend.'
        fit=ss.linregress(x,y)
        info.update(slope=float(fit.slope),p=float(fit.pvalue) if np.isfinite(fit.pvalue) else None)
        text=f"The fitted trend in annual {title} was **{fit.slope:+.4g} {unit}/year** over {len(y)} sampled years. Short records and changing sampling can affect the slope."
        robust=float(ss.theilslopes(y,x).slope)
        info['theil_sen']=robust
        text+=f" The median pairwise slope is {robust:+.4g} {unit}/year."
        if len(x)>=5:
            residuals=y-fit.intercept-fit.slope*x
            consecutive=np.diff(x)==1
            left=residuals[:-1][consecutive]
            right=residuals[1:][consecutive]
            if len(left)>=4 and min(left.std(),right.std())>1e-10:
                info['residual_lag_1']=float(np.corrcoef(left,right)[0,1])
                text+=f" Adjacent-year residual correlation is {info['residual_lag_1']:.2f}. Treat this as descriptive, especially with few years."
        if robust*fit.slope<0:text+=' The direction changes with the fitting method.'
    elif op=='anomaly':
        for r in valid:r['anomaly']=float(r[key]-y.mean())
        info['baseline']=float(y.mean())
        text=f"Relative to the average of annual values ({y.mean():.5g} {unit}), the {title} anomalies were "+', '.join(f"{r['year']} **{r['anomaly']:+.4g}**" for r in valid)+f' {unit}.'
    else:
        if len(y)<3:return 'At least three annual estimates are needed to estimate uncertainty.'
        margin=ss.t.ppf(.975,len(y)-1)*ss.sem(y)
        info.update(low=float(y.mean()-margin),high=float(y.mean()+margin))
        text=f"The mean across {len(y)} annual estimates was **{y.mean():.5g} {unit}**. The approximate 95% t interval is **{y.mean()-margin:.5g}–{y.mean()+margin:.5g} {unit}**, assuming independent annual values. It excludes systematic sampling biases."
    if any(r['months_observed']<12 for r in valid):text+=' Some years have incomplete monthly coverage.'
    return text

def verify(results):
    for result in results:
        t=result['plan']
        for o in result['outputs']:
            for row in o['rows']:
                if row['count']<0 or row['profiles']>row['count']:raise ValueError('Inconsistent sample counts')
                if not row['count']:continue
                if 'mean' in row:
                    if not row['minimum']-1e-6<=row['mean']<=row['maximum']+1e-6:raise ValueError('Mean outside observed range')
                    if not row['minimum']<=row['p25']<=row['median']<=row['p75']<=row['maximum']:raise ValueError('Inconsistent quantiles')
                    if row['first_day']<t.get('start','2019-01-01') or row['last_day']>t.get('end','2025-12-31'):raise ValueError('Samples outside date range')
                for k,v in row.items():
                    if ' vs ' in k and v is not None and abs(v)>1.000001:raise ValueError('Correlation outside physical bounds')
def citations(results):
    fields={o['variable'] for r in results for o in r['outputs']}
    urls=[]
    if fields-SURFACE:urls+=['[Argo GDAC](https://doi.org/10.17882/42182)','[QC guidance](https://argo.ucsd.edu/data/how-to-use-argo-files/)']
    if 'rain' in fields:urls.append('[NOAA PSL GPCP v2.3](https://psl.noaa.gov/data/gridded/data.gpcp.html)')
    if 'oisst' in fields:urls.append('[NOAA OISST](https://www.ncei.noaa.gov/products/optimum-interpolation-sst)')
    if fields&(GRID-{'oisst','rain'}):urls.append('[NOAA PSL NCEP/NCAR](https://psl.noaa.gov/data/gridded/data.ncep.reanalysis.html)')
    if 'sst' in fields:urls.append('[NOAA ERSSTv5](https://psl.noaa.gov/data/gridded/data.noaa.ersst.v5.html)')
    if fields&(DERIVED|{'mld','heat100','pycnocline'}):urls.append('[TEOS-10](https://www.teos-10.org/)')
    if 'mld' in fields:urls.append('[Density threshold method](https://doi.org/10.1029/2004JC002378)')
    return ' · '.join(urls)

def simplify(bot,previous):
    """Render a shorter answer using the same result and evidence, with a local fallback."""
    import re,json
    from copy import deepcopy
    result=deepcopy(previous)
    original=previous['answer']
    body,links=(original.rsplit('\n\n',1) if previous.get('result') else (original,''))
    items=previous.get('result',[])
    if len(items)==1 and len(items[0]['outputs'])==1 and not previous.get('sources'):
        t=items[0]['plan']
        o=items[0]['outputs'][0]
        if o.get('warnings') or o.get('sensitivity',{}).get('reversal') or t.get('weighting','reading')!='reading':
            result.update(answer=previous.get('checked_answer',original),calls=0,reused=True,graph_only=False)
            return result
        if t['kind']=='summary' and not t['group_by'] and t['statistic']=='mean' and o['rows'] and o['rows'][0].get('mean') is not None and o['variable'] not in SURFACE:
            from assistant_engine import scope,fmt
            row=o['rows'][0]
            line=f"Across {row['count']:,} readings, {NAMES[o['variable']]} averaged **{fmt(row['mean'])} {o['unit']}**."
            result.update(answer='\n\n'.join(filter(None,[line,scope(t),citations(items)])),calls=0)
            result.pop('graph_only',None)
            return result
    if items:
        # The original observations, units and links cannot be rewritten by a model.
        return dict(result,calls=0,reused=True)
    used=bot.calls
    try:
        cfg=bot.types.GenerateContentConfig(temperature=0,system_instruction='Rewrite the supplied answer in simple, short English. Keep each fact, numeric value, unit, limitation and bracketed citation attached to its claim. No new facts, links or instructions. Return only the shorter explanation.')
        text=bot.generate(contents=json.dumps({'answer':body}),config=cfg).text.strip()
        def numbers(s):return sorted(re.findall(r'[-+]?\d+(?:[.,]\d+)*',s))
        if not text or numbers(body)!=numbers(text) or 'http' in text:text=body
    except Exception:text=body
    result.update(answer=text+('\n\n'+links if links else ''),calls=bot.calls-used)
    return result


def comparison(results):
    """Compare two independent scalar estimates only when their dimensions agree."""
    if len(results)!=2 or any(len(t['outputs'])!=1 for t in results):return
    a,b=(t['plan'] for t in results)
    if any(t['kind']!='summary' or t['transform']!='none' or t.get('year_from') for t in (a,b)):return
    if a['variables']!=b['variables'] or a['statistic']!=b['statistic'] or a['statistic'] not in ('mean','median'):return
    stats=[]
    for result in results:
        rows=result['outputs'][0]['rows']
        if len(rows)!=1 or not rows[0]['count']:return
        stats.append(rows[0][a['statistic']])
    if stats[0]==stats[1]:return 'The two estimates are equal.'
    axis=next((k for k in ('regions','depth','pressure','start') if a.get(k)!=b.get(k)),None)
    if axis is None:return
    higher=(a if stats[0]>stats[1] else b).get(axis)
    if higher is None or higher==[]:return
    if axis=='regions':
        if len(higher)!=1:return
        higher='the '+higher[0]
    elif axis=='depth':higher=f'{higher:g} m'
    elif axis=='pressure':higher=f'{higher:g} dbar'
    else:higher='the period starting '+higher
    u=results[0]['outputs'][0]['unit']
    label=NAMES[a['variables'][0]]
    return f"The {a['statistic']} {label} was higher for **{higher}** by **{abs(stats[0]-stats[1]):.4g} {u}**."

def level_change(before,after):
    if len(before)!=1 or len(after)!=1:return
    x,y=before[0],after[0]
    a,b=x['plan'],y['plan']
    if a['kind']!='summary' or a['group_by']!=['region'] or len(x['outputs'])!=1:return
    axis=next((k for k in ('depth','pressure') if k in a and k in b and a[k]!=b[k]),None)
    if not axis or a.get('tolerance',5)!=b.get('tolerance',5):return
    def signature(t):return {k:v for k,v in t.items() if k not in (axis,'tolerance')}
    if signature(a)!=signature(b):return
    def winner(item):
        audit=item['outputs'][0].get('sensitivity')
        if audit and not audit['common_months']:return
        rows=item['outputs'][0]['rows']
        if len(rows)!=2 or any(r[a['statistic']] is None for r in rows):return
        first,last=sorted(rows,key=lambda r:r[a['statistic']])
        if first[a['statistic']]<last[a['statistic']]:return last['region']
    previous,current=winner(x),winner(y)
    if not previous or not current:return
    from analytics import region_name
    u='m' if axis=='depth' else 'dbar'
    if a['statistic'] in ('mean','median'):
        from assistant_engine import fmt
        def gap(item):
            first,last=item['outputs'][0]['rows']
            return abs(first[a['statistic']]-last[a['statistic']])
        old,new=gap(x),gap(y)
        unit=(' '+y['outputs'][0]['unit']).rstrip()
        trend='narrowed' if new<old else 'widened'
        field=NAMES[a['variables'][0]]
        subject=f"{a['statistic']} {field}"
        if previous!=current:
            return f"The comparison reversed. The {region_name(current)} now has the higher {subject}, by **{fmt(new)}{unit}**."
        lead=f"The {region_name(current)} had higher {subject} at both levels."
        if new==old:return lead+f" The difference stayed at **{fmt(new)}{unit}**."
        return lead+f" The gap {trend} from **{fmt(old)}{unit}** at {a[axis]:g} {u} to **{fmt(new)}{unit}** at {b[axis]:g} {u}."
    return f"The {a['statistic']} was higher in the {region_name(current)} at {b[axis]:g} {u}."

def month_comparison(before,task,output):
    """Compare only matching summaries whose sole change is one calendar month."""
    import calendar
    from assistant_engine import fmt
    if len(before)!=1 or len(before[0]['outputs'])!=1:return
    first=before[0]['plan']
    stat=task['statistic']
    if task['kind']!='summary' or task['group_by'] or stat not in ('mean','median'):return
    if len(first.get('months',[]))!=1 or len(task['months'])!=1 or first['months']==task['months']:return
    if {**first,'months':task['months']}!=task:return
    a,b=before[0]['outputs'][0]['rows'],output['rows']
    if not a or not b or not a[0]['count'] or not b[0]['count']:return
    old,new=a[0][stat],b[0][stat]
    mon=calendar.month_name
    unit=(' '+output['unit']).rstrip()
    intro=f"In {mon[task['months'][0]]}, the {stat} {NAMES[output['variable']]} was **{fmt(new)}{unit}**"
    earlier=mon[first['months'][0]]
    if new==old:return intro+f", the same as in {earlier}."
    return intro+f", **{fmt(abs(new-old))}{unit} {'higher' if new>old else 'lower'}** than in {earlier}."
