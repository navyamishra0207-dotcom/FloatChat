"""Typed local analysis for adjusted profiles. Model text never becomes SQL."""
from typing import Literal
from pydantic import field_validator,BaseModel,ConfigDict,Field,model_validator
from datetime import date
import calendar,json
import duckdb
from adjusted_inventory import ROOT
from qc_policy import local_checks

Var=Literal['temperature','salinity','doxy','chlorophyll','ph','nitrate','bbp700','pressure','depth_m','ct','sigma0','oxygen_sat','aou','mld','thermocline','halocline','pycnocline','heat100','sst','oisst','wind','wind_u','wind_v','latent','sensible','rain']
Basin=Literal['Arabian Sea','Bay of Bengal']
Group=Literal['day','region','year','month','calendar_month','season','platform','cycle','depth_band']
NAMES=dict(temperature='temperature',salinity='salinity',doxy='dissolved oxygen',chlorophyll='chlorophyll-a',ph='pH',nitrate='nitrate',bbp700='particle backscatter at 700 nm',pressure='pressure',depth_m='depth')
UNITS=dict(temperature='°C',salinity='PSU',doxy='µmol/kg',chlorophyll='mg/m³',ph='',nitrate='µmol/kg',bbp700='m⁻¹',pressure='dbar',depth_m='m')
DIAGNOSTICS={'mld','thermocline','pycnocline','halocline','heat100'}
DERIVED={'ct','sigma0','aou','oxygen_sat'}
NAMES.update(ct='Conservative Temperature',sigma0='potential density anomaly σ₀',aou='apparent oxygen utilization',oxygen_sat='oxygen saturation',mld='mixed layer depth',thermocline='thermocline depth',halocline='halocline depth',pycnocline='pycnocline depth',heat100='upper 100 m heat content relative to 0 °C',sst='NOAA monthly sea surface temperature')
UNITS.update(ct='°C',sigma0='kg/m³',aou='µmol/kg',oxygen_sat='%',mld='m',thermocline='m',halocline='m',pycnocline='m',heat100='GJ/m²',sst='°C')
GRID={'oisst','wind','wind_u','wind_v','latent','sensible','rain'}
SURFACE=GRID|{'sst'}
NAMES.update(oisst='NOAA daily sea surface temperature',wind='10 m wind vector magnitude',wind_u='eastward wind',wind_v='northward wind',latent='latent heat flux',sensible='sensible heat flux',rain='precipitation')
UNITS.update(oisst='°C',wind='m/s',wind_u='m/s',wind_v='m/s',latent='W/m²',sensible='W/m²',rain='mm/day')
BIO={'doxy','chlorophyll','ph','nitrate','bbp700'}
GROUPS={'day':"strftime(time,'%Y-%m-%d')",'region':'region','year':'year','month':"strftime(time,'%Y-%m')",'calendar_month':'month(time)',
        'platform':'platform','cycle':'cycle','depth_band':'floor(depth_m/50)*50',
        'season':"case when month(time) in (12,1,2) then 'DJF' when month(time)<=5 then 'MAM' when month(time)<=8 then 'JJA' else 'SON' end"}
class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False,strict=True)

class Test(Strict):
    variable:Var
    op:Literal['<','<=','=','>=','>']
    value:float

class Task(Strict):
    kind:Literal['summary','inverse','correlation','profile','map','extreme','rank','coverage']='summary'
    variables:list[Var]=Field(min_length=1,max_length=9)
    regions:list[Basin]=Field(default_factory=list,max_length=2)
    start:str|None=None
    end:str|None=None
    months:list[int]=Field(default_factory=list,max_length=12)
    platform:int|None=Field(None,gt=0)
    cycle:int|None=Field(None,ge=0)
    pressure:float|None=Field(None,ge=0,le=2000)
    depth:float|None=Field(None,ge=0,le=2000)
    tolerance:float|None=Field(None,ge=0,le=2000)
    conditions:list[Test]=Field(default_factory=list,max_length=10)
    group_by:list[Group]=Field(default_factory=list,max_length=3)
    statistic:Literal['mean','median','minimum','maximum','std','count','floats','profiles','range','p25','p75','percentile','iqr','months_observed']='mean'
    percentile:float|None=Field(None,ge=0,le=100)
    bounds:tuple[float,float]|None=None
    target:float|None=None
    radius:float|None=Field(None,ge=0)
    output:Literal['depth_m','pressure']='depth_m'
    weighting:Literal['reading','profile','float','month','grid']='reading'
    common:bool=False
    delayed:bool=False
    minimum_floats:int=Field(1,ge=1,le=10000)
    crossing:Literal['shallowest','deepest']|None=None
    max_gap:float=Field(25,gt=0,le=100)
    year_from:int|None=Field(None,ge=1,le=5)
    transform:Literal['none','difference','percent','trend','anomaly','confidence']='none'
    descending:bool=True
    limit:int=Field(5,ge=1,le=100)
    @field_validator("bounds",mode="before")
    @classmethod
    def json_bounds(cls,value):
        return tuple(value) if isinstance(value,list) else value

    @model_validator(mode='after')
    def validate_task(self):
        if self.crossing:
            if self.kind!='inverse' or self.target is None or self.output!='depth_m' or self.variables!=['temperature'] or self.depth is not None or self.pressure is not None or self.conditions or self.radius is not None:
                raise ValueError('Use a single temperature crossing in metres without other filters on levels')
        grouped=(self.group_by in (['region','year'],['region','month'],['region','calendar_month']) or (len(self.regions)==1 and self.group_by in (['year'],['month'],['calendar_month']))) and self.weighting in ('reading','float','profile') and not self.common and self.minimum_floats==1
        if self.delayed or self.common or self.weighting!='reading' or self.minimum_floats>1:
            if self.kind!='summary' or self.statistic!='mean' or self.transform!='none' or (self.group_by not in ([],['region']) and not grouped) or len(self.variables)!=1 or self.variables[0] not in BIO|{'temperature','salinity'} or (not self.group_by and len(self.regions)!=1):
                raise ValueError('Sampling options need a regional mean of a single Argo measurement')
            if self.common and (len(self.regions)==1 or self.group_by!=['region']):
                raise ValueError('Shared months require both regions')
        if (self.statistic=='percentile')!=(self.percentile is not None):
            raise ValueError('Percentile needs its requested percentage from 0 to 100')
        if self.statistic in ('percentile','iqr','months_observed') and self.kind not in ('summary','rank'):
            raise ValueError('Use summary or rank for this statistic')
        keys=set(self.variables)|{c.variable for c in self.conditions}
        if 'day' in self.group_by and (keys!={'oisst'} or not self.start or not self.end or (date.fromisoformat(self.end)-date.fromisoformat(self.start)).days>365):raise ValueError('Daily series need OISST and at most one year')
        if keys&(DIAGNOSTICS|SURFACE):
            if len(keys)>1 or 'depth_band' in self.group_by or self.depth is not None or self.pressure is not None or self.kind in ('extreme','map','profile','inverse','correlation'):
                raise ValueError('Monthly and profile diagnostics need separate tasks without level filters')
            if keys&SURFACE and (self.cycle is not None or self.platform or self.statistic in ('profiles','floats') or set(self.group_by)&{'platform','cycle','depth_band'}):
                raise ValueError('Regional grid products have no float or cycle identifiers')
        if self.transform!='none':
            if self.kind!='summary' or self.group_by!=['year'] or len(self.variables)!=1 or len(self.regions)!=1:
                raise ValueError('Use one regional annual series per transformation')
            if self.transform=='percent' and self.variables[0] in ('ct','sst','oisst','temperature','ph','wind_u','wind_v','latent','sensible'):raise ValueError('Use a difference for Celsius or pH')
        extended=bool(self.start and self.end and self.start.startswith('2026-') and self.end.startswith('2026-'))
        if extended and (not (keys<=BIO or (keys<={'temperature','salinity','pressure','depth_m'} and (ROOT.parent.parent/'v9_core'/'manifest.json').exists())) or self.year_from or self.transform!='none'):
            raise ValueError('Use a single available 2026 release')
        for s in [self.start,self.end]:
            if s and (date.fromisoformat(s).isoformat()!=s or not '2005-01-01'<=s<=('2026-12-31' if extended else '2025-12-31')):raise ValueError('Use 2005–2025 only')
            if s=='':raise ValueError('Empty date')
        if self.end and self.end<'2019' and not self.start:self.start='2005-01-01'
        if self.start and self.end and self.start>self.end:raise ValueError('Reversed dates')
        if any(not 1<=m<=12 for m in self.months):raise ValueError('Month outside 1–12')
        if self.bounds is not None:
            if self.kind!='inverse' or self.target is not None or self.radius is not None or self.bounds[0]>=self.bounds[1]:
                raise ValueError('Use ordered inverse bounds without target or radius')
        elif self.kind=='inverse' and self.target is None:raise ValueError('Target or bounds required')
        if self.kind!='inverse' and (self.target is not None or self.radius is not None):raise ValueError('Targets require an inverse calculation')
        if self.kind=='correlation' and len(self.variables)<2:raise ValueError('Correlation needs at least two variables')
        if self.kind in ('inverse','profile','extreme','map','rank') and len(self.variables)!=1:raise ValueError('Use separate tasks per variable')
        if self.kind=='rank' and not self.group_by:raise ValueError('Choose ranking groups')
        if self.kind=='profile' and (self.platform is None or self.cycle is None):raise ValueError('Profile needs float ID and cycle')
        if self.group_by and self.kind not in ('summary','coverage','rank','correlation'):raise ValueError('Use separate filters without grouping')
        for a in (self.variables,self.group_by,self.regions):
            if len(a)!=len(set(a)):raise ValueError('Repeated field')
        if self.depth is not None and self.pressure is not None:raise ValueError('Choose depth or pressure')
        if self.tolerance is not None and self.depth is None and self.pressure is None:raise ValueError('Tolerance needs a center')
        if self.kind=='extreme' and self.statistic not in ('maximum','minimum'):raise ValueError('Specify minimum or maximum')
        return self

class Plan(Strict):
    tasks:list[Task]=Field(default_factory=list,max_length=6)
    science:str|None=Field(None,max_length=1800)
    message:str|None=Field(None,max_length=700)
    @model_validator(mode='after')
    def valid(self):
        if not (self.tasks or self.science or self.message):raise ValueError('Empty plan')
        if self.message and (self.tasks or self.science):raise ValueError('Ask for clarification separately')
        if sum(len(t.variables) for t in self.tasks)>12:raise ValueError('Split into smaller comparisons')
        for i,t in enumerate(self.tasks):
            if t.year_from:
                if t.year_from>i:raise ValueError('Reference an earlier task')
                src=self.tasks[t.year_from-1]
                if src.kind!='rank' or src.group_by!=['year'] or src.limit!=1:raise ValueError('Reference a single ranked year')
        return self

def table_for(variables):
    return 'Sprof' if BIO.intersection(variables) else 'prof'

def region_id(name):return name.upper().replace(' ','_')
def region_name(name):return name.replace('_',' ').title().replace(' Of ',' of ')

def bound(variable):
    # Compare using native NetCDF precision, including exact decimal endpoints.
    return '?::DOUBLE' if variable=='depth_m' else '?::FLOAT'

def sql_filter(t,variables):
    needed=set(variables)|{c.variable for c in t.conditions}
    monthly=bool(needed&SURFACE)
    diagnostic=bool(needed&DIAGNOSTICS)
    if needed&DERIVED:needed.update(['temperature','salinity'])
    if needed&{'oxygen_sat','aou'}:needed.add('doxy')
    clauses=[] if monthly else ['pressure_qc=1','time_qc=1','position_qc=1']
    if diagnostic:clauses.append('screened='+('true' if local_checks.get() else 'false'))
    params=[]
    for name,value,op in [('platform',t.platform,'='),('cycle',t.cycle,'=')]:
        if value is not None:clauses.append(name+op+'?');params.append(value)
    if t.start:clauses.append('time>=?::DATE');params.append(t.start)
    if t.end:clauses.append("time<(?::DATE+INTERVAL 1 DAY)");params.append(t.end)
    if t.months:clauses.append('month(time) in (select unnest(?))');params.append(t.months)
    if t.regions:clauses.append('region in (select unnest(?))');params.append([region_id(s) for s in t.regions])
    for k,value in [('pressure',t.pressure),('depth_m',t.depth)]:
        if value is not None:
            delta=5 if t.tolerance is None else t.tolerance
            clauses.append(f'{k} between {bound(k)} and {bound(k)}');params.extend([value-delta,value+delta])
    for c in t.conditions:
        clauses.append(f'{c.variable} {c.op} {bound(c.variable)}');params.append(c.value)
    for v in sorted(needed):
        clauses.append(v+' is not null')
        if v not in DERIVED|DIAGNOSTICS|SURFACE|{'pressure','depth_m'}:clauses.append(v+'_qc=1')
        if local_checks.get():
            if v=='temperature':clauses.append('temperature between (case when depth_m<=50 then 10 when depth_m<=200 then 5 when depth_m<=500 then 3 else 1 end) and 35 and temperature_spike<>1')
            if v=='salinity':clauses.append('salinity between 20 and 42 and salinity_spike<>1')
            if v in ('chlorophyll','doxy','bbp700'):clauses.append(v+'>=0')
    if t.delayed:
        clauses.extend([t.variables[0]+"_mode='D'", "pressure_mode='D'"])
    if t.kind=='inverse' and not t.crossing:
        v=t.variables[0]
        if t.bounds is None and t.radius is None:t.radius={'temperature':.1,'salinity':.1,'doxy':1,'ph':.01,'bbp700':.00001,'chlorophyll':.01}.get(v,.1)
        clauses.append(f'{v} between {bound(v)} and {bound(v)}')
        params.extend(t.bounds or [t.target-t.radius,t.target+t.radius])
    if needed&GRID:
        # A separate validated view is bound to a single field per task.
        table='environment'
        if not t.start:clauses.append("year>=2019" if not t.end or t.end>='2019' else "year>=2005")
        return table,' AND '.join(clauses),params
    table='monthly' if monthly else 'diagnostics' if diagnostic else table_for(needed)+('_derived' if needed&DERIVED else '')
    return table,' AND '.join(clauses),params

def records(cursor):
    names=[d[0] for d in cursor.description]
    import math
    return [{k:(None if isinstance(v,float) and not math.isfinite(v) else v.isoformat() if isinstance(v,date) else v)
             for k,v in zip(names,row)} for row in cursor.fetchall()]

def execute_task(db,t):
    outputs=[]
    for selection in ([t.variables] if t.kind=='correlation' else [[v] for v in t.variables]):
        v=selection[0]
        table,where,params=sql_filter(t,selection)
        if table=='environment':
            # Field comes exclusively from the closed Var enum.
            if v not in GRID:raise ValueError('Unknown grid field')
            db.execute(f"create or replace view environment as select year,region,time,source_file,NULL as platform,NULL as profile_index,value as {v} from regional_grid where field='{v}'")
        elif table not in ('prof','Sprof'):
            for src in (['prof'] if table=='diagnostics' else [table.split('_')[0]]):
                raw=ROOT/(src+'_checked.parquet')
                if raw.exists() and (ROOT/(table+'.parquet')).stat().st_mtime_ns<raw.stat().st_mtime_ns:raise ValueError('Rebuild derived data')
        base=f' FROM {table} WHERE {where}'
        from sampling_v8 import prepare, crossings
        audit=None
        if t.crossing:
            base,params=crossings(db,base,params,t)
        elif t.kind=='summary' and t.statistic=='mean' and table in ('prof','Sprof') and v in BIO|{'temperature','salinity'} and (t.group_by==['region'] or (not t.group_by and len(t.regions)==1)):
            audit,base,params=prepare(db,base,params,t,v)
        groups=[f'{GROUPS[g]} AS "{g}"' for g in t.group_by]
        prefix=', '.join(groups)+', ' if groups else ''
        suffix=' GROUP BY '+','.join(str(i+1) for i in range(len(groups))) if groups else ''
        ordering=' ORDER BY '+','.join(str(i+1) for i in range(len(groups))) if groups else ''
        value=t.output if t.kind=='inverse' else v
        count='list(distinct source_file) as source_files,count(*) AS "count",count(distinct platform) as floats,count(distinct (platform,profile_index)) as profiles'
        if v in SURFACE:count='list(distinct source_file) as source_files,count(*) AS "count",0 AS floats,0 AS profiles'
        aggs=f'''{count}, min(time)::date as first_day,max(time)::date as last_day,
                 count(distinct date_trunc('month',time)) as months_observed,
                 avg({value}) as mean,min({value}) as minimum,max({value}) as maximum,
                 stddev_samp({value}) as std,quantile_cont({value},0.25) as p25,
                 median({value}) as median,quantile_cont({value},0.75) as p75,
                 max({value})-min({value}) as "range"'''
        if t.statistic=='months_observed' and not groups:
            aggs+=", list(distinct strftime(time,'%Y-%m') order by strftime(time,'%Y-%m')) as matching_months"
        if t.statistic=='percentile':
            aggs+=f',quantile_cont({value}::DOUBLE,{t.percentile/100}) AS percentile'
        if t.statistic=='iqr':
            aggs+=f',quantile_cont({value}::DOUBLE,.75)-quantile_cont({value}::DOUBLE,.25) AS iqr'
        if t.kind=='correlation':
            aggs=count+", min(time)::date as first_day,max(time)::date as last_day,count(distinct date_trunc('month',time)) as months_observed,"+','.join(f'corr({a},{b}) AS "{a} vs {b}"' for i,a in enumerate(selection) for b in selection[i+1:])
        if 'season' in t.group_by:
            order=["case season when 'DJF' then 1 when 'MAM' then 2 when 'JJA' then 3 else 4 end" if g=='season' else str(i+1) for i,g in enumerate(t.group_by)]
            ordering=' ORDER BY '+','.join(order)
        if t.kind=='rank':
            ordering=f' ORDER BY "{t.statistic}" '+('DESC' if t.descending else 'ASC')+' NULLS LAST'
        if t.kind=='inverse':
            prefix="case when grouping(region)=1 then 'ALL' else region end as region,"
            suffix=" GROUP BY GROUPING SETS ((region),())"
            ordering=" ORDER BY 1"
        # Medians and derived variables bypass the mean-only sampling audit.
        overlap=t.kind=='summary' and t.group_by==['region'] and audit is None
        if overlap:aggs+=",list(distinct date_trunc('month',time)) as sampled_months"
        maximum=t.limit if t.kind=='rank' else 1000
        rows=records(db.execute('SELECT '+prefix+aggs+base+suffix+ordering+f' LIMIT {maximum+1}',params))
        files=sorted({f for r in rows[:maximum] for f in (r.pop('source_files') or [])})
        result=dict(variable=v,source=table,files=files,unit=UNITS[value],rows=rows[:maximum],truncated=len(rows)>maximum)
        if overlap:
            calendars=[set(row.pop('sampled_months') or []) for row in rows]
            if len(calendars)==2:
                result['common_months']=len(calendars[0]&calendars[1])
        from analysis_v9 import screening,groups as group_stats,by_depth
        if t.kind=='summary' and table=='Sprof' and v in BIO:
            result['qc_audit']=screening(db,base,params,v,t.delayed)
        if t.kind=='summary' and table in ('prof','Sprof') and t.statistic=='mean' and groups and audit is None and set(t.group_by)<={'region','month','calendar_month','year'}:
            group_stats(db,base,params,t,v,result['rows'])
        if t.kind=='correlation' and table in ('prof','Sprof') and not groups and len(selection)==2 and t.depth is None and t.pressure is None and not t.conditions:
            result['conditioned']=by_depth(db,base,params,selection)
        if t.kind=='correlation' and table in ('prof','Sprof') and len(t.regions)==1 and not groups and len(selection)==2:
            from analysis_v9 import calendar_diagnostics
            result['monthly_diagnostics']=calendar_diagnostics(db,base,params,selection)
        if audit is not None:
            result['sensitivity']=audit
            for row in rows:
                if row['count']:
                    r=row.get('region') or region_id(t.regions[0])
                    row['mean']=audit['regions'][r][t.weighting]
                    row['weighting']=t.weighting
        if rows and rows[0]['count']:
            if t.kind=='correlation' and len(selection)==2 and not groups:
                # Keep all pairs for small samples, deterministic thinning for large charts.
                a,b=selection
                stride=max(1,(rows[0]['count']+4999)//5000)
                stmt=f'SELECT {a},{b},depth_m AS sample_depth FROM (SELECT *, row_number() OVER (ORDER BY platform,profile_index,level_index) AS seq'+base+f') WHERE (seq-1)%{stride}=0'
                result['pairs']=records(db.execute(stmt,params))
            if t.kind=='inverse':
                result['histogram']=records(db.execute(f'SELECT region,floor({value}/25)*25 AS "start",floor({value}/25)*25+25 AS "end",count(*) AS "count"'+base+' GROUP BY 1,2,3 ORDER BY 1,2',params))
                if v in ('temperature','salinity') and not local_checks.get():
                    result['spikes']=db.execute(f'SELECT count(*)'+base+f' AND {v}_spike=1',params).fetchone()[0]
            if t.kind in ('profile','map','extreme'):
                if t.kind=='map':
                    stmt='SELECT DISTINCT platform,cycle,time,region,latitude,longitude'+base+' ORDER BY time LIMIT 20000'
                else:
                    order='depth_m' if t.kind=='profile' else v+(' ASC' if t.statistic=='minimum' else ' DESC')
                    stmt=f'SELECT platform,cycle,time,region,latitude,longitude,depth_m,pressure,{v} as reading'+base+' ORDER BY '+order+(' LIMIT 1' if t.kind=='extreme' else ' LIMIT 10000')
                result['points']=records(db.execute(stmt,params))
        outputs.append(result)
    return dict(plan=t.model_dump(exclude_none=True),outputs=outputs)

from functools import lru_cache
from copy import deepcopy

def observation_paths(path,t):
    if t.start and t.start.startswith('2026-'):
        ext=ROOT.parent.parent/'v8_inventory'/'bgc2026.parquet'
        if path.name=='prof_checked.parquet':ext=ROOT.parent.parent/'v9_core'/'core2026.parquet'
        if path.name not in ('prof_checked.parquet','Sprof_checked.parquet') or not ext.exists():raise ValueError('Historical Argo and 2026 BGC extracts are separate. The requested extension is unavailable.')
        return [str(ext)]
    paths=[str(path)]
    if (t.start or t.end or '2019')<'2019' and not set(t.variables)&GRID:
        older=ROOT.parent/'historical'/path.name
        if not older.exists():raise ValueError('Historical Argo data have not been installed yet.')
        paths.insert(0,str(older))
    return paths

@lru_cache(maxsize=64)
def cached_task(encoded,signature,screen):
    t=Task.model_validate_json(encoded)
    required={sql_filter(t,fields)[0] for fields in ([t.variables] if t.kind=='correlation' else [[v] for v in t.variables])}
    with duckdb.connect(config={'threads':3,'memory_limit':'1GB'}) as db:
        db.execute("SET TimeZone='UTC'")
        for name in ('prof','Sprof','prof_derived','Sprof_derived','diagnostics'):
            path=ROOT/(name+('_checked' if name in ('prof','Sprof') else '')+'.parquet')
            if path.exists() and name in required:
                paths=observation_paths(path,t)
                db.read_parquet(paths).create_view(name)
        if 'environment' in required and (ROOT/'environment.parquet').exists():
            db.read_parquet(str(ROOT/'environment.parquet')).create_view('regional_grid')
        if 'monthly' in required and (ROOT/'ersst.parquet').exists():
            db.read_parquet(observation_paths(ROOT/'ersst.parquet',t) if 'sst' in t.variables else str(ROOT/'ersst.parquet')).create_view('grid')
            db.execute("""create view monthly as select region,year,time,weighted_avg(sst,cos(radians(latitude))) as sst,
                'NOAA ERSSTv5' as source_file, NULL as platform, NULL as profile_index from grid group by 1,2,3""")
        return execute_task(db,t)

from timing_v10 import timed
@timed('computation')
def run(tasks):
    from qc_policy import revision
    signature=revision()
    results=[]
    for task in tasks:
        t=task.model_copy(deep=True)
        if t.year_from:
            source=results[t.year_from-1]['outputs'][0]['rows']
            if not source:raise ValueError('No year could be selected for the dependent calculation.')
            year=source[0]['year']
            t.start,t.end=f'{year}-01-01',f'{year}-12-31'
        result=deepcopy(cached_task(t.model_dump_json(),signature,local_checks.get()))
        results.append(result)
    return results
