"""FloatChat numerical backend. All statistics are observation-weighted."""
from pathlib import Path
from unittest import result
import pandas as pd
import numpy as np
import qc_policy as qc

DATA = Path(__file__).resolve().parents[1] / 'Data' / 'processed'
VARIABLES = {'temperature':'incois_clean','salinity':'incois_clean','doxy':'doxy_clean','pressure':'incois_clean','depth_m':'incois_clean'}
LIMITS = {'temperature': (0,35), 'salinity': (20,42)}
UNITS = {'temperature':'degree_Celsius','salinity':'PSU','doxy':'micromole/kg','pressure':'decibar','depth_m':'m'}
LOW_COUNT = 30
SCREENING_VERSION = '3.2-depth-aware'

def bad_measurement(df, variable):

    if variable == 'temperature':
        return candidate_depth_flags(df)

    return ~df[variable].between(
        *LIMITS[variable]
    )

def candidate_depth_flags(df):
    """Provisional regional temperature screening."""

    d = df["depth_m"]

    minimum = np.select(
        [
            d <= 50,
            d <= 200,
            d <= 500
        ],
        [
            10,
            5,
            3
        ],
        default=1
    )

    return (
        df["temperature"].lt(minimum)
        | df["temperature"].gt(35)
    )


def quality_warnings(variable, filters, count, excluded):
    if not filters.get('screened',True):
        warnings=['Screening disabled. Initial cleaning still applies. Means are observation-weighted.']
    elif qc.official.get():
        warnings=['Official Argo raw QC 1 required for pressure, position, time and each queried measurement. Missing flags excluded. Means are observation-weighted.',
                  'Raw measurements are not delayed-mode adjusted values.']
    else:
        warnings=['Legacy local screening only. Official flags are not applied. Means are observation-weighted.']
    if not qc.official.get() and filters.get('screened',True) and variable in LIMITS:
        warnings.append('Provisional regional screening, not official QC. In-range values may still be erroneous.')
        if variable == 'temperature':
            warnings.append(
                'V3.2 applies provisional depth-aware '
                'temperature screening. Minimum '
                'temperatures are 10, 5, 3 and 1°C '
                'depending on depth; maximum is 35°C.'
            )
    if qc.official.get() and variable=='doxy' and filters.get('screened',True):
        warnings.append('Most raw oxygen measurements are not flagged good. Coverage can be sparse. Use adjusted BGC oxygen for scientific analysis.')
    if excluded: warnings.append(f"{excluded:,} {'measurement' if excluded==1 else 'measurements'} excluded by screening.")
    if count == 0: warnings.append('No qualifying observations.')
    elif count < LOW_COUNT: warnings.append(f'Low sample count (<{LOW_COUNT}); observations may not be independent.')
    if variable != 'doxy' and filters.get('year') in (None,2025) and (not filters.get('end_date') or str(filters['end_date'])[:10]>='2025-01-01'):
        warnings.append('INCOIS 2025 coverage ends March 27 in Bay of Bengal and April 1 in Arabian Sea.')
    return warnings

def oxygen_unit():
    report=pd.read_csv(DATA/'cleaning_report.csv')
    units=report.loc[report.source.eq('DOXY'),'unit_doxy']
    if units.empty or units.isna().any() or units.astype(str).str.strip().nunique()!=1 or units.astype(str).str.strip().iloc[0]!='micromole/kg':
        raise ValueError('Verify DOXY units before analysis')
    return 'micromole/kg'

REGIONS = {'bay of bengal':'BAY_OF_BENGAL','arabian sea':'ARABIAN_SEA'}

def query_data(variable, region=None, year=None, month=None, pressure=None,
               tolerance=5, depth=None, depth_tolerance=5, platform=None, cycle=None, screened=True):
    variable = variable.lower().strip()
    if variable not in VARIABLES: raise ValueError(f'Choose from {list(VARIABLES)}')
    filters=[]
    if region is not None:
        key=region.lower().replace('_',' ').strip()
        if key not in REGIONS: raise ValueError('Unknown region')
        filters.append(('region','==',REGIONS[key]))
    if year is not None:
        if year not in range(2019,2026): raise ValueError('Year must be 2019–2025')
        filters.append(('year','==',year))
    if month is not None and month not in range(1,13): raise ValueError('Invalid month')
    for col,value,tol in [('pressure',pressure,tolerance),('depth_m',depth,depth_tolerance)]:
        if value is not None:
            if not np.isfinite(value) or not np.isfinite(tol) or tol<0: raise ValueError('Invalid depth/pressure or tolerance')
            filters.extend([(col,'>=',value-tol),(col,'<=',value+tol)])
    for col,value in [('platform',platform),('cycle',cycle)]:
        if value is not None: filters.append((col,'==',int(value)))
    if variable=='doxy': oxygen_unit()
    cols=list(dict.fromkeys(['region','year','platform','cycle','time','latitude','longitude','pressure','depth_m',variable]))
    df=qc.read(VARIABLES[variable],cols,filters,{variable})
    if month is not None: df=df[df.time.dt.month.eq(month)]
    missing = int(df[variable].isna().sum())
    df = df.dropna(subset=[variable])
    bad=qc.rejected(df) if qc.official.get() else bad_measurement(df,variable) if variable in LIMITS else pd.Series(False,index=df.index)
    flagged=int(bad.sum())
    unknown=int(qc.missing(df).sum()) if qc.official.get() else None
    if screened:df=df[~bad]
    df.attrs['qc_missing']=unknown
    df.attrs.update(missing_count=missing, flagged_count=flagged, excluded_count=flagged if screened else 0, screened=screened)
    return df

def statistics(variable, **filters):
    variable=variable.lower().strip()
    df=query_data(variable,**filters)
    s=df[variable].astype(float)
    result={'variable':variable,'filters':filters,'count':len(s),'weighting':'per observation','source':VARIABLES[variable]}
    for name,fn in [('mean','mean'),('minimum','min'),('maximum','max'),('median','median'),('std','std')]:
        value=getattr(s,fn)()
        result[name]=float(value) if pd.notna(value) else None
    result.update(df.attrs)
    result['unit']=UNITS[variable]
    result['screening_range'] = None if variable == 'temperature' else (list(LIMITS[variable]) if variable in LIMITS else None)
    result['screening_rule'] = 'Depth-aware minimum: 10/5/3/1°C; maximum: 35°C' if variable == 'temperature' else None
    result['warnings']=quality_warnings(variable,filters,len(df),df.attrs['excluded_count'])
    if qc.official.get():
        result['screening_range']=None
        result['screening_rule']='GDAC raw QC 1' if filters.get('screened',True) else 'Disabled'
    result['coverage_start']=str(df.time.min()) if len(df) else None
    result['coverage_end']=str(df.time.max()) if len(df) else None
    return result

def compare_regions(variable, **filters):
    return {r:statistics(variable,region=r,**filters) for r in REGIONS.values()}

def add_coverage(result,df,variable,frequency):
    if frequency=='yearly':
        valid=df.loc[~df.excluded & df[variable].notna()]
        counts=valid.time.dt.month.groupby([valid.region,valid.period]).nunique()
        result['months_observed']=[int(counts.get((r.region,r.period),0)) for r in result.itertuples()]
        partial=result.months_observed.between(1,11)
        result.loc[partial,'status']=result.loc[partial,'status']+' · partial year'
    if not qc.official.get():
        result.drop(columns='qc_missing',inplace=True)

def time_series(variable, frequency='monthly', **filters):
    variable=variable.lower().strip()
    if frequency not in ['monthly','yearly']: raise ValueError('Choose monthly or yearly')
    screened=filters.pop('screened',True)
    df=query_data(variable,screened=False,**filters).copy()
    fmt='%Y-%m' if frequency=='monthly' else '%Y'
    df['period']=df.time.dt.strftime(fmt)
    df['flagged']=qc.rejected(df) if qc.official.get() else bad_measurement(df,variable) if variable in LIMITS else False
    df['unknown']=qc.missing(df) if qc.official.get() else False
    df['excluded']=df.flagged & screened
    df.loc[df.excluded,variable]=np.nan
    df[variable]=df[variable].astype(float)
    result=df.groupby(['region','period']).agg(mean=(variable,'mean'),min=(variable,'min'),max=(variable,'max'),count=(variable,'count'),qc_missing=('unknown','sum'),flagged_count=('flagged','sum'),excluded_count=('excluded','sum'))
    regions=[REGIONS[filters['region'].lower().replace('_',' ').strip()]] if filters.get('region') else list(REGIONS.values())
    years=[filters['year']] if filters.get('year') else list(range(2019,2026))
    months=[filters['month']] if filters.get('month') else list(range(1,13))
    periods=[f'{y}-{m:02d}' for y in years for m in months] if frequency=='monthly' else [str(y) for y in years]
    result=result.reindex(pd.MultiIndex.from_product([regions,periods],names=['region','period'])).reset_index()
    for col in ['count','flagged_count','excluded_count']: result[col]=result[col].fillna(0).astype(int)
    result['status']=np.where(result['count']==0,'no qualifying data',np.where(result['count']<LOW_COUNT,'low sample count','available'))
    add_coverage(result,df,variable,frequency)
    result.attrs.update(unit=UNITS[variable],screened=screened,warnings=quality_warnings(variable,{**filters,'screened':screened},int(result['count'].sum()),int(result.excluded_count.sum())))
    return result

def json_records(df):
    """Convert a result table to JSON-compatible records (NaN becomes null)."""
    import json
    return json.loads(df.to_json(orient='records',date_format='iso'))

def vertical_profile(variable, platform, cycle, **filters):
    return query_data(variable,platform=platform,cycle=cycle,**filters).sort_values(['time','pressure'])

def float_locations(variable='temperature', **filters):
    return query_data(variable,**filters)[['region','platform','cycle','time','latitude','longitude']].drop_duplicates()

def correlation(region=None, year=None, screened=True):
    oxygen_unit()
    filters=[('match_status','==','MATCHED')]
    if region is not None: filters.append(('region','==',REGIONS[region.lower().replace('_',' ').strip()]))
    if year is not None:
        if year not in range(2019,2026): raise ValueError('Invalid year')
        filters.append(('year','==',year))
    cols=['temperature','salinity','doxy','pressure']
    df=qc.read('master_argo',cols+['depth_m'],filters,set(cols)).dropna(subset=cols)
    bad=qc.rejected(df) if qc.official.get() else bad_measurement(df,'temperature') | bad_measurement(df,'salinity')
    excluded=int(bad.sum()) if screened else 0
    if screened: df=df[~bad]
    matrix=df[cols].corr()
    return {'count':len(df),'correlation':matrix,'excluded_count':excluded,'flagged_count':int(bad.sum()),'screened':screened,'warnings':quality_warnings('temperature',{'year':year,'screened':screened},len(df),excluded)+['Matched observations only; correlation does not imply causation.']}

# V3 advanced retrieval API. Existing V2 functions remain unchanged.
import operator
OPS = {'>':operator.gt, '>=':operator.ge, '<':operator.lt, '<=':operator.le, '==':operator.eq}

def advanced_data(variable, *, conditions=None, start_date=None, end_date=None,
                  depth_min=None, depth_max=None, pressure_min=None, pressure_max=None,
                  region=None, year=None, month=None, screened=True,
                  _retain_flagged=False):
    """Return local observations; date endpoints are inclusive calendar days (UTC).
    Cross-source conditions use matched rows and canonical INCOIS metadata.
    """
    if variable not in VARIABLES: raise ValueError('Unknown variable')
    if not isinstance(screened,bool): raise ValueError('screened must be boolean')
    conditions = conditions or []
    if len(conditions)>10: raise ValueError('At most ten conditions')
    needed={variable}
    for c in conditions:
        if set(c)!={'variable','op','value'} or c['variable'] not in VARIABLES or c['op'] not in OPS or isinstance(c['value'],bool) or not np.isfinite(c['value']):
            raise ValueError('Invalid condition')
        needed.add(c['variable'])
    cross='doxy' in needed and bool(needed & {'temperature','salinity'})
    source='master_argo' if cross else 'doxy_clean' if 'doxy' in needed else 'incois_clean'
    if 'doxy' in needed: oxygen_unit()
    filters=[('match_status','==','MATCHED')] if cross else []
    if region is not None:
        key=region.lower().replace('_',' ').strip()
        if key not in REGIONS: raise ValueError('Unknown region')
        filters.append(('region','==',REGIONS[key]))
    if year is not None:
        if year not in range(2019,2026): raise ValueError('Invalid year')
        filters.append(('year','==',year))
    if month is not None and month not in range(1,13): raise ValueError('Invalid month')
    for col,lo,hi in [('depth_m',depth_min,depth_max),('pressure',pressure_min,pressure_max)]:
        for x in (lo,hi):
            if x is not None and (not np.isfinite(x) or not 0<=x<=2000): raise ValueError('Invalid depth/pressure bound')
        if lo is not None and hi is not None and lo>hi: raise ValueError('Reversed bounds')
        if lo is not None: filters.append((col,'>=',lo))
        if hi is not None: filters.append((col,'<=',hi))
    dates=[]
    for d in (start_date,end_date):
        t=pd.Timestamp(d,tz='UTC') if d is not None else None
        if t is not None and (pd.isna(t) or t.year not in range(2019,2026) or t!=t.normalize()): raise ValueError('Use calendar dates in 2019–2025')
        dates.append(t)
    start,end=dates
    if start is not None and end is not None and start>end: raise ValueError('Reversed dates')
    cols=list(dict.fromkeys(['region','year','platform','cycle','time','latitude','longitude','pressure','depth_m']+sorted(needed)+(['doxy_pressure','doxy_time','doxy_latitude','doxy_longitude'] if cross else [])))
    df=qc.read(source,cols,filters,needed)
    if start is not None: df=df[df.time>=start]
    if end is not None: df=df[df.time<end+pd.Timedelta(days=1)]
    if month is not None: df=df[df.time.dt.month.eq(month)]
    before=len(df); df=df.dropna(subset=list(needed)); missing=before-len(df)
    bad=pd.Series(False,index=df.index)
    if qc.official.get():bad=qc.rejected(df)
    else:
        for v in needed & LIMITS.keys(): bad |= bad_measurement(df,v)
    # Count flags within the requested measurement conditions, not the wider scope.
    for c in conditions:
        df=df[OPS[c['op']](df[c['variable']],c['value'])]
    bad=bad.loc[df.index]
    flagged=int(bad.sum())
    unknown=int(qc.missing(df).sum()) if qc.official.get() else None
    if _retain_flagged:
        df=df.assign(_flagged=bad)
    elif screened:
        df=df[~bad]
    warnings=quality_warnings('temperature' if cross else variable,{'year':year,'end_date':end_date,'screened':screened},len(df),flagged if screened else 0)
    if cross: warnings.append('Matched observations only; time, depth and location filters use canonical INCOIS metadata. Oxygen metadata retained separately.')
    if screened and needed & LIMITS.keys(): warnings.append('Screening applies to requested temperature/salinity variables, including condition variables.')
    warnings.append('Missing count is before measurement conditions; flagged/excluded counts are after conditions.')
    if cross and qc.official.get() and screened:
        warnings.append('Both instruments must pass QC. Most raw oxygen records are not flagged good.')
    df.attrs.update(qc_missing=unknown,source=source,missing_count=missing,flagged_count=flagged,excluded_count=flagged if screened else 0,screened=screened,warnings=warnings,screening_version="GDAC raw 1" if qc.official.get() else SCREENING_VERSION)
    return df

def advanced_statistics(variable, **filters):
    df=advanced_data(variable,**filters); s=df[variable].astype(float)
    return {'variable':variable,'unit':UNITS[variable],'count':len(df),**{k:float(x) if pd.notna(x) else None for k,x in [('mean',s.mean()),('minimum',s.min()),('maximum',s.max()),('median',s.median()),('std',s.std())]},**df.attrs}

def inverse_query(variable,target,tolerance,output='depth_m',**filters):
    if output not in ('depth_m','pressure'): raise ValueError('Output must be depth or pressure')
    if not np.isfinite(target) or not np.isfinite(tolerance) or tolerance<0: raise ValueError('Invalid target or tolerance')
    conditions=list(filters.pop('conditions',[]) or [])
    conditions += [{'variable':variable,'op':'>=','value':target-tolerance},{'variable':variable,'op':'<=','value':target+tolerance}]
    df=advanced_data(variable,conditions=conditions,**filters); s=df[output].astype(float)
    bins=[-np.inf,1,10,50,100,500,1000,np.inf]
    labels=['<=1','1–10','10–50','50–100','100–500','500–1000','>1000']
    distribution=pd.cut(s,bins=bins,labels=labels).value_counts(sort=False)
    closest=None
    if df.empty:
        candidates=advanced_data(variable,conditions=conditions[:-2],**filters)
        if len(candidates):
            delta=(candidates[variable].astype(float)-target).abs()
            closest={'absolute_difference':float(delta.min()),'observation':json_records(candidates.loc[[delta.idxmin()]])[0],'note':'Closest qualifying observation, not a match.'}
    from inverse_analysis import enrich
    return {**enrich(df,variable,output,filters),'distribution':{str(k):int(v) for k,v in distribution.items()},'closest':closest,'preview_rows':min(100,len(df)),'variable':variable,'target':target,'tolerance':tolerance,'output':output,'unit':UNITS[output],'count':len(df),'minimum':float(s.min()) if len(s) else None,'maximum':float(s.max()) if len(s) else None,'mean':float(s.mean()) if len(s) else None,'median':float(s.median()) if len(s) else None,'rows':json_records(df.head(100)),**df.attrs}

def extreme_value(variable,direction='max',**filters):
    if direction not in ('min','max'): raise ValueError('Invalid direction')
    df=advanced_data(variable,**filters); value=getattr(df[variable],direction)()
    ties=df[df[variable].eq(value)]
    return {'variable':variable,'unit':UNITS[variable],'value':float(value) if pd.notna(value) else None,'count':len(df),'tie_count':len(ties),'preview_rows':min(100,len(ties)),'rows':json_records(ties.head(100)),**df.attrs}

def rank_values(variable,n=5,group='platform',metric='max',direction='desc',**filters):
    if type(n)!=int or not 1<=n<=100 or group not in ('platform','year','month','region','observation') or metric not in ('mean','min','max') or direction not in ('asc','desc'): raise ValueError('Invalid ranking parameters')
    df=advanced_data(variable,**filters); attrs=dict(df.attrs)
    if group=='observation':
        ranked=df.sort_values(variable,ascending=direction=='asc',kind='stable').head(n)
    else:
        if group=='month': df=df.assign(month=df.time.dt.strftime('%Y-%m'))
        ranked=df.groupby(group)[variable].agg(value=metric,count='count').reset_index().sort_values('value',ascending=direction=='asc',kind='stable').head(n)
    return {'variable':variable,'unit':UNITS[variable],'count':len(df),'group':group,'metric':metric if group!='observation' else 'observed value','direction':direction,'rows':json_records(ranked),**attrs}


def advanced_time_series(variable, frequency='monthly', **filters):
    if frequency not in ('monthly','yearly'): raise ValueError('Invalid frequency')
    screened=filters.get('screened',True)
    df=advanced_data(variable,_retain_flagged=True,**filters)
    attrs=dict(df.attrs)
    fmt='%Y-%m' if frequency=='monthly' else '%Y'
    df=df.assign(period=df.time.dt.strftime(fmt),excluded=df._flagged & screened,unknown=qc.missing(df) if qc.official.get() else False)
    df[variable]=df[variable].astype(float).mask(df.excluded)
    result=df.groupby(['region','period']).agg(mean=(variable,'mean'),min=(variable,'min'),max=(variable,'max'),count=(variable,'count'),qc_missing=('unknown','sum'),flagged_count=('_flagged','sum'),excluded_count=('excluded','sum'))
    start=pd.Timestamp(filters.get('start_date') or '2019-01-01')
    end=pd.Timestamp(filters.get('end_date') or '2025-12-31')
    if filters.get('year') is not None:
        y=filters['year']; start=max(start,pd.Timestamp(f'{y}-01-01')); end=min(end,pd.Timestamp(f'{y}-12-31'))
    months=pd.period_range(start,end,freq='M') if start<=end else []
    periods=sorted({p.strftime(fmt) for p in months if filters.get('month') is None or p.month==filters['month']})
    regions=[REGIONS[filters['region'].lower().replace('_',' ').strip()]] if filters.get('region') else list(REGIONS.values())
    result=result.reindex(pd.MultiIndex.from_product([regions,periods],names=['region','period'])).reset_index()
    for c in ('count','flagged_count','excluded_count','qc_missing'): result[c]=result[c].fillna(0).astype(int)
    result['status']=np.where(result['count']==0,'no qualifying data',np.where(result['count']<LOW_COUNT,'low sample count','available'))
    add_coverage(result,df,variable,frequency)
    result.attrs.update(attrs,unit=UNITS[variable])
    if not result['count'].sum(): result.attrs['warnings'].append('No qualifying observations after screening.')
    return result
