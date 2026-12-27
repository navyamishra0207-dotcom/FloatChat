"""Compare estimands on the same retained observations. Never use an error field as a weight."""
from analytics import records,region_name

def prepare(db, base, args, task, v):
    # Aggregate by profile first. No additional full-row copy of the Argo tables.
    db.execute(f"""CREATE OR REPLACE TEMP TABLE profile_units AS SELECT region,platform,profile_index,
        date_trunc('month',time) AS ym, count(*) AS n,sum({v}::double) AS total,
        avg(latitude) AS latitude,avg(longitude) AS longitude,
        count(*) filter({v}_mode='D') AS delayed_levels,
        count(*) filter({v}_error IS NULL OR NOT isfinite({v}_error)) AS unknown_errors,
        count(*) filter({v}_error<0) AS negative_errors,
        max({v}_error) filter(isfinite({v}_error) AND {v}_error>=0) AS max_reported_error
        {base} GROUP BY 1,2,3,4""",args)
    db.execute("""CREATE OR REPLACE TEMP TABLE shared_ym AS SELECT ym FROM profile_units
                  GROUP BY ym HAVING count(distinct region)=2""")
    common=db.execute('select count(*) from shared_ym').fetchone()[0]
    if task.common:
        db.execute('delete from profile_units where ym not in (select ym from shared_ym)')
        base+=" AND date_trunc('month',time) IN (SELECT ym FROM shared_ym)"
    if task.minimum_floats>1:
        base+=' AND region IN (SELECT region FROM profile_units GROUP BY region HAVING count(distinct platform)>=?)'
        args=args+[task.minimum_floats]
    stats=records(db.execute("""WITH p AS (
       SELECT region,sum(total)/sum(n) AS reading,avg(total/n) AS profile,
       sum(n) AS readings,count(*) AS profiles,count(distinct ym) AS n_months,
       sum(delayed_levels) AS delayed_levels,sum(unknown_errors) AS unknown_errors,
       sum(negative_errors) AS negative_errors,max(max_reported_error) AS max_reported_error
       FROM profile_units GROUP BY region),
       f AS (SELECT region,avg(a) AS "float",count(*) AS floats,max(n)/sum(n) AS largest_share
       FROM (SELECT region,platform,sum(total)/sum(n) AS a,sum(n) AS n FROM profile_units GROUP BY 1,2) GROUP BY 1),
       m AS (SELECT region,avg(a) AS "month",avg(a) filter(ym in (select ym from shared_ym)) AS common_month_mean
       FROM (SELECT region,ym,sum(total)/sum(n) AS a FROM profile_units GROUP BY 1,2) GROUP BY 1)
       SELECT * FROM p JOIN f USING(region) JOIN m USING(region) ORDER BY region"""))
    regions={s.pop('region'):s for s in stats if s['floats']>=task.minimum_floats}
    from analysis_v9 import sensitivity
    sensitivity(db,regions)
    audit=dict(regions=regions,common_months=common,reversal=False,weighting=task.weighting)
    if len(regions)==2:
        a,b=regions.values()
        audit['reversal']=any((a['reading']-b['reading'])*(a[k]-b[k])<0 for k in ('float','profile'))
    audit['locations']=records(db.execute("""SELECT region,round(latitude,0) AS latitude,
        round(longitude,0) AS longitude,count(*) AS profiles FROM profile_units
        WHERE region IN (SELECT region FROM profile_units GROUP BY region HAVING count(distinct platform)>=?)
        GROUP BY 1,2,3 ORDER BY 1,2,3""",[task.minimum_floats]))
    return audit,base,args

def crossings(db,base,args,t):
    # Exact hits survive isolated levels. Never interpolate past a rejected intervening level.
    order='ASC' if t.crossing=='shallowest' else 'DESC'
    db.execute(f"""CREATE OR REPLACE TEMP TABLE crossing_points AS
        WITH levels AS (SELECT region,time,source_file,platform,profile_index,level_index,temperature,depth_m,
          lag(depth_m) over w AS z0, lag(temperature) over w AS t0, lag(level_index) over w AS i0
          {base} WINDOW w AS (PARTITION BY platform,profile_index ORDER BY depth_m,level_index)),
        candidates AS (SELECT * EXCLUDE(depth_m),CASE WHEN abs(temperature::DOUBLE-?)<1e-6 THEN depth_m
          WHEN abs(i0-level_index)=1 AND depth_m-z0>0 AND depth_m-z0<=?
          AND ((temperature>? AND t0<?) OR (temperature<? AND t0>?))
          THEN z0+(depth_m-z0)*(?-t0::DOUBLE)/(temperature::DOUBLE-t0) END AS depth_m FROM levels)
        SELECT * FROM candidates WHERE depth_m IS NOT NULL
        QUALIFY row_number() over(PARTITION BY platform,profile_index ORDER BY depth_m {order},level_index)=1""",
        args+[t.target,t.max_gap]+[t.target]*5)
    return ' FROM crossing_points WHERE true',[]

def warning(audit,unit):
    regions=audit['regions']
    if len(regions)!=2:return ''
    a,b=regions.values()
    if not audit['common_months']:
        return '**No shared calendar months.** These are separate sample summaries. A simultaneous comparison is unavailable.'+(' The ranking depends on weighting as well.' if audit['reversal'] else '')
    if audit['reversal']:
        return (f"**The ranking depends on sampling.** With equal weight per float, the Arabian Sea averaged "
                f"{a['float']:.4g} and the Bay of Bengal {b['float']:.4g} {unit}. "
                f"Equal weight per profile gives {a['profile']:.4g} and {b['profile']:.4g}, respectively. "
                "The samples do not establish a consistent basin-wide ordering.")
    if a['n_months']!=b['n_months'] or audit['common_months']<a['n_months']:
        return f"Both seas were sampled in {audit['common_months']} shared month{'s' if audit['common_months']!=1 else ''}. Coverage differs between regions."
    return ''


