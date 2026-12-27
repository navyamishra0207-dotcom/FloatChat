"""Local, parameter-aware checks. SQL fields are exclusively validated Task enums."""
from analytics import records, GROUPS, region_name, NAMES

def screening(db,base,args,v,delayed):
    if v not in ('nitrate','doxy','bbp700','chlorophyll','ph'):return []
    # Preserve all original conditions including minimum support and the shared month selection.
    original=base.replace(' AND '+v+'>=0','') if v!='nitrate' else base
    from qc_policy import local_checks
    unfiltered=original.replace(" AND "+v+"_mode='D' AND pressure_mode='D'","") if delayed else original
    passed=(f"{v}>=0" if local_checks.get() and v!='nitrate' else 'true')
    if delayed:passed+=f" and {v}_mode='D' and pressure_mode='D'"
    return records(db.execute(f"""select region,platform,{v}_mode as sensor_mode,pressure_mode,
        count(*) filter({passed}) retained,avg({v}) filter({passed}) retained_mean,
        count(*) as qc_levels,count(*) filter({v}<0) as negative_estimates,
        avg({v}) as qc_mean,avg({v}) filter({v}>=0) as nonnegative_mean,
        count(*) filter({v}_error<0) as negative_error_fields,
        count(*) filter({v}_error is null or not isfinite({v}_error)) as unknown_error_fields
        {unfiltered} group by 1,2,3,4 order by 1,2,3,4""",args))

def sensitivity(db,regions):
    # Count each occupied one-degree cell once, without filling unsampled cells.
    for reg,stats in regions.items():
        cells,estimate=db.execute("""select count(*),sum(v*w)/sum(w) from
        (select floor(latitude) lat,floor(longitude) lon,sum(total)/sum(n) v,
          cos(radians(floor(latitude)+0.5)) w from profile_units where region=? group by 1,2)""",[reg]).fetchone()
        stats.update(occupied_cells=cells,grid=estimate)
        lo,hi=db.execute("""with a as (select platform,sum(total) s,sum(n) n from profile_units
          where region=? group by platform), b as (select (sum(s) over()-s)/nullif(sum(n) over()-n,0) v from a)
          select min(v),max(v) from b""",[reg]).fetchone()
        stats.update(omit_one_min=lo,omit_one_max=hi)

def groups(db,base,args,t,v,rows):
    # Same grouping expressions as the main calculation. Partition the sampling units independently.
    keys=','.join(GROUPS[g]+' AS k'+str(i) for i,g in enumerate(t.group_by))
    ids=','.join('k'+str(i) for i in range(len(t.group_by)))
    raw=records(db.execute(f"""with p as (select {keys},platform,profile_index,
        count(*) n,sum({v}::double) total {base} group by {ids},platform,profile_index),
        f as (select {ids},platform,sum(n) n,sum(total) total,count(*) np,sum(total/n) ps
        from p group by {ids},platform)
        select {ids},max(n)/sum(n) largest_share,avg(total/n) float_mean,
        sum(ps)/sum(np) profile_mean,sum(total)/sum(n) reading_mean
        from f group by {ids}""",args))
    lookup={tuple(r['k'+str(i)] for i in range(len(t.group_by))):r for r in raw}
    for r in rows:
        stats=lookup[tuple(r[g] for g in t.group_by)]
        r.update({k:stats[k] for k in ['largest_share','float_mean','profile_mean','reading_mean']})
        if t.statistic=='mean':r['mean']=r[t.weighting+'_mean']
        r['weighting']=t.weighting

def by_depth(db,base,args,selection):
    x,y=selection
    return records(db.execute(f"""select z as depth_m,count(*) as pairs,count(distinct platform) as floats,
        corr({x},{y}) as correlation
        {base.replace(' WHERE ',' CROSS JOIN (VALUES (10),(25),(50),(100),(150),(200),(300),(500),(750),(1000),(1500)) d(z) WHERE ',1)}
        AND abs(depth_m-z)<=5 group by z having count(*)>=3 order by z""",args))

def cautions(t,o):
    notes=[]
    audit=o.get('sensitivity',{})
    regions=audit.get('regions',{})
    for key,a in regions.items():
        if a['largest_share']>.5 and a['floats']>2:
            notes.append(f"One float supplied {a['largest_share']:.1%} of the {region_name(key)} readings.")
    if len(regions)==2 and audit.get('common_months'):
        a,b=regions.values()
        if (a['reading']-b['reading'])*(a['grid']-b['grid'])<0:
            first,second=regions
            notes.append(f"The ranking reverses when sampled 1° cells are weighted by area instead of counting each reading equally "
                         f"({region_name(first)} {a['grid']:.3f}, {region_name(second)} {b['grid']:.3f} {o['unit']}). "
                         "Unsampled cells are excluded. The samples cannot establish which sea has the greater overall mean.")
        if all(x['omit_one_min'] is not None for x in [a,b]):
            if min(a['omit_one_min']-b['reading'],a['reading']-b['omit_one_max'])<0<max(a['omit_one_max']-b['reading'],a['reading']-b['omit_one_min']):
                notes.append('Omitting a single float can reverse the reading-weighted ranking.')
    if t.get('weighting')=='grid' and not any('Unsampled cells' in n for n in notes):
        notes.append('This averages the sampled 1° cells by area. Unsampled cells are excluded.')
    if t.get('delayed'):
        notes.append('Both pressure and the requested sensor must be in delayed mode. This can change which floats contribute.')
    if o.get('qc_audit'):
        neg=sum(a['negative_estimates'] for a in o['qc_audit'])
        total=sum(a['qc_levels'] for a in o['qc_audit'])
        removed=sum(a['qc_levels']-a['retained'] for a in o['qc_audit'])
        if t.get('delayed') and removed:
            dropped={a['platform'] for a in o['qc_audit']}-{a['platform'] for a in o['qc_audit'] if a['retained']}
            notes.append(f"The combined mode and sign filters removed {removed:,} of {total:,} QC-1 readings and excluded {len(dropped)} entire float(s) from this selection.")
        if neg and o['variable']=='nitrate':
            if t.get('delayed'):
                eligible=[a for a in o['qc_audit'] if a['retained']]
                total=sum(a['retained'] for a in eligible)
                neg=sum(a['negative_estimates'] for a in eligible)
            notes.append(f"Retained {neg:,} of {total:,} QC-1 estimates below zero. Near zero, sensor noise can give negative estimates. Removing them can raise the mean. [GO-BGC guidance](https://www.go-bgc.org/data/data-faq)")
        elif neg:
            from qc_policy import local_checks
            notes.append(f"Local screening {'excluded' if local_checks.get() else 'retained'} {neg:,} negative {NAMES[o['variable']]} estimates out of {total:,} QC-1 readings.")
        if any(a['negative_error_fields'] for a in o['qc_audit']):
            notes.append('Some reported error fields are negative. They cannot be interpreted as uncertainty bounds.')
    if o.get('conditioned'):
        vals=[r['correlation'] for r in o['conditioned'] if r['correlation'] is not None]
        if vals and min(vals)<0<max(vals):notes.append('The correlation changes sign across depth bands. The pooled coefficient can hide opposing relationships.')
        notes.append('Correlations describe paired readings. Repeated profiles are not independent, and association alone cannot establish cause.')
    if o.get('monthly_diagnostics'):
        notes.append('Monthly and lagged comparisons are exploratory. No significance tests or multiple-testing claims are made.')
    supported=[r for r in o['rows'] if r.get('largest_share')]
    if supported:
        dominant=max(supported,key=lambda r:r['largest_share'])
        if dominant['largest_share']>.5:
            label=' · '.join(str(dominant[k]).replace('_',' ').title() for k in t['group_by'])
            notes.append(f"One float contributed {dominant['largest_share']:.1%} of the readings in {label}. Treat changes in sampling as a possible explanation.")
    return list(dict.fromkeys(notes))


def calendar_diagnostics(db,base,args,selection):
    """Exploratory, descriptive relationships between observed months. Never bridge gaps."""
    x,y=selection
    return records(db.execute(f"""with m as (
        select date_trunc('month',time) ym, avg({x}) xx,avg({y}) yy,count(*) n,
        count(distinct platform) nf {base} group by 1),
        anomalies as (
        select *,xx-avg(xx) over(partition by month(ym)) ax,
        yy-avg(yy) over(partition by month(ym)) ay,
        count(*) over(partition by month(ym)) ny from m)
        select l as lag_months,count(*) as month_pairs,
        corr(a.xx,b.yy) as raw_r, count(*) filter(a.ny>=3 and b.ny>=3) anomaly_pairs,
        case when count(*) filter(a.ny>=3 and b.ny>=3)>=6 then corr(a.ax,b.ay) filter(a.ny>=3 and b.ny>=3) end as anomaly_r,
        min(least(a.nf,b.nf)) as least_floats
        from anomalies a cross join range(-3,4) d(l)
        join anomalies b on b.ym=a.ym+l*interval '1 month'
        group by l having count(*)>=6 order by l""",args))
