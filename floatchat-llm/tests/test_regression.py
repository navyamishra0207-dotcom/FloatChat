"""Run against your existing local Parquet files. No API calls or writes."""
import math
import query_engine as q
from pprint import pprint

def check(label, condition):
    if not condition: raise AssertionError(label)
    print('PASS:',label)

r=q.statistics('temperature',region='Arabian Sea',year=2022,pressure=500)
check('Temperature regression',r['count']==1490 and math.isclose(r['mean'],12.619433285886009,abs_tol=1e-8))
r=q.statistics('doxy',region='Arabian Sea',year=2022,pressure=100)
check('Oxygen regression',r['count']==673 and math.isclose(r['mean'],80.39664017286202,abs_tol=1e-8))
for screened,count,mean in [(True,1978,35.90838112459868),(False,2187,34.20482756157253)]:
    r=q.statistics('salinity',region='Arabian Sea',year=2022,pressure=100,screened=screened)
    check(f'Salinity regression screened={screened}',r['count']==count and math.isclose(r['mean'],mean,abs_tol=1e-8))
r=q.inverse_query('temperature',0,.1)
pprint(r)
check('Near-zero screened matches excluded',r['count']==0 and r['minimum'] is None and r['excluded_count']==833 and r['closest'] is not None)
r=q.inverse_query('temperature',0,.1,screened=False)
check('Unscreened inverse retains observations',r['count']==833 and r['excluded_count']==0 and sum(r['distribution'].values())==833)
r=q.advanced_statistics('doxy',conditions=[dict(variable='doxy',op='<',value=20)],year=2022)
check('Threshold regression',r['count']==27070)
r=q.advanced_statistics('temperature',start_date='2022-01-01',end_date='2022-06-30',depth_min=100,depth_max=500)
check('Date/depth regression',r['count']==40730 and not any('2025' in w for w in r['warnings']))
r=q.advanced_statistics('temperature',conditions=[dict(variable='temperature',op='>',value=20),dict(variable='salinity',op='>',value=35)],depth_min=100,depth_max=500)
check('Multiple conditions regression',r['count']==72759)
r=q.extreme_value('temperature',year=2022)
check('Extreme regression',math.isclose(r['value'],31.61400032043457,abs_tol=1e-8))
r=q.rank_values('temperature',year=2022)
check('Ranking regression',len(r['rows'])==5 and r['rows'][0]['platform']==2902264)
t=q.advanced_time_series('temperature',region='Bay of Bengal',start_date='2023-01-01',end_date='2023-12-31',pressure_min=95,pressure_max=105)
print(t.to_string(index=False))
check('Time series missing periods',len(t)==12 and t['count'].sum()==346 and t.loc[t.period.isin(['2023-05','2023-08']),'mean'].isna().all())
for kwargs in [dict(depth_min=500,depth_max=100),dict(start_date='2024-01-01',end_date='2023-01-01')]:
    try: q.advanced_data('temperature',**kwargs)
    except ValueError: print('PASS: invalid bounds rejected')
    else: raise AssertionError('Invalid bounds accepted')
print('ALL REGRESSION CHECKS PASSED')
