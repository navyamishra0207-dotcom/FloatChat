"""Summaries over observed levels, with a separate local spike diagnostic."""
import numpy as np
import pandas as pd
import qc_policy as qc

PROFILE=['platform','cycle','time','latitude','longitude']
KEY=PROFILE+['pressure']
STEP=25

def check_levels(frame,variable,official):
    """Conservative local application of Argo test 9. Do not modify GDAC flags."""
    frame=frame.sort_values(KEY).reset_index(drop=True)
    group=frame.groupby(PROFILE,sort=False).ngroup()
    eligible=~frame.duplicated(KEY,keep=False)&frame[variable].notna()
    if official:
        eligible &= ~qc.rejected(frame)
    p=frame.pressure.astype(float)
    x=frame[variable].astype(float)
    valid=eligible.copy()
    for offset in (1,-1):
        gap=(p-p.shift(offset))*offset
        valid &= group.eq(group.shift(offset)) & eligible.shift(offset,fill_value=False) & gap.gt(0) & gap.le(25)
    left,right=x.shift(),x.shift(-1)
    score=(x-(left+right)/2).abs()-(left-right).abs()/2
    shallow,deep={'temperature':(6.,2.),'salinity':(.9,.3)}[variable]
    threshold=np.where(p<500,shallow,deep)
    out=frame.loc[valid,KEY+[variable]].copy()
    out['spike']=(score>threshold)[valid]
    for key,val in [('shallower',left),('deeper',right),('shallower_dbar',p.shift()),('deeper_dbar',p.shift(-1))]:
        out[key]=val[valid]
    return out

def inspect_matches(df,variable,screened):
    # Fetch the whole profile, including adjacent levels outside the target band.
    checked=0
    spikes=[]
    for year,subset in df.groupby('year'):
        frame=qc.read('incois_clean',KEY+[variable],[('year','==',int(year))],{variable})
        frame=frame[frame.platform.isin(subset.platform.unique())]
        levels=check_levels(frame,variable,screened and qc.official.get())
        links=subset[KEY+[variable]].assign(row_id=subset.index).merge(levels,on=KEY+[variable],validate='m:1')
        checked+=len(links)
        if links.spike.any():
            spikes.append(links.loc[links.spike])
    return checked,pd.concat(spikes,ignore_index=True) if spikes else pd.DataFrame()

def summary(series):
    lo,mid,hi=series.astype(float).quantile([.25,.5,.75])
    return dict(count=len(series),q1=float(lo),median=float(mid),q3=float(hi))

def enrich(df,variable,output,filters):
    if df.empty:return {}
    grouped=df.groupby('region')
    regions={name:summary(g[output]) for name,g in grouped}
    edges=np.arange(0,max(STEP,df[output].max())+STEP,STEP)
    bins=[]
    for name,g in grouped:
        counts=np.histogram(g[output],bins=edges)[0]
        bins.extend(dict(region=name,start=int(a),end=int(b),count=int(n)) for a,b,n in zip(edges,edges[1:],counts))
    extra=dict(**summary(df[output]),regions=regions,histogram=bins,
               start=df.time.min().date().isoformat(),end=df.time.max().date().isoformat())
    if variable not in ('temperature','salinity'):return extra
    checked,spikes=inspect_matches(df,variable,filters.get('screened',True))
    review=dict(checked=checked,count=len(spikes),examples=[])
    if len(spikes):
        kept=df.loc[~df.index.isin(spikes.row_id),output]
        review['median_without']=float(kept.median()) if len(kept) else None
        for row in spikes.head(20).to_dict('records'):
            original=df.loc[row['row_id']]
            review['examples'].append(dict(platform=int(row['platform']),cycle=int(row['cycle']),
                region=original.region,date=row['time'].isoformat(),depth_m=float(original.depth_m),
                **{key:float(row[key]) for key in ['pressure',variable,'shallower','deeper','shallower_dbar','deeper_dbar']}))
    extra['spike_review']=review
    return extra

def describe(r):
    var=r['variable']
    label={'temperature':'Temperature','salinity':'Salinity','doxy':'Dissolved oxygen','depth_m':'Depth','pressure':'Pressure'}[var]
    vu={'temperature':'°C','salinity':'PSU','doxy':'µmol/kg','depth_m':'m','pressure':'dbar'}[var]
    dim='depth' if r['output']=='depth_m' else 'pressure'
    u='m' if dim=='depth' else 'dbar'
    lines=[f"**Median {dim} · {r['median']:.2f} {u}** for {label.lower()} {r['target']:g} ± {r['tolerance']:g} {vu}.",
           f"The middle 50% of {r['count']:,} matching observations fell between **{r['q1']:.2f} and {r['q3']:.2f} {u}**."]
    table=['| Region | Median | Middle 50% | Observations |','|---|---:|---:|---:|']
    for key,row in r['regions'].items():
        name=key.replace('_',' ').title().replace(' Of ',' of ')
        table.append(f"| {name} | {row['median']:.2f} {u} | {row['q1']:.2f}–{row['q3']:.2f} {u} | {row['count']:,} |")
    lines.append('\n'.join(table))
    lines.append(f"Observed range {r['minimum']:.2f}–{r['maximum']:.2f} {u} · {r['start']} to {r['end']}. Each reading counts equally. Repeated samples from one float can influence the median.")
    review=r.get('spike_review')
    if review and review['count']:
        ex=review['examples'][0]
        text=(f"**Local spike check flagged {review['count']:,} of {review['checked']:,} testable readings.** "
              f"Float {ex['platform']}, cycle {ex['cycle']}, recorded {ex[var]:.3f} {vu} at {ex['depth_m']:.2f} m "
              f"({ex['pressure']:g} dbar). Adjacent levels measured {ex['shallower']:.3f} and {ex['deeper']:.3f} {vu}. "
              "The calculation retains flagged readings.")
        if review['median_without'] is not None:
            text+=f" Without them the median would be {review['median_without']:.2f} {u}."
        lines.append(text)
    if review and review['checked']<r['count']:
        lines.append(f"{r['count']-review['checked']:,} readings lacked suitable neighbors for the local spike check.")
    return lines
