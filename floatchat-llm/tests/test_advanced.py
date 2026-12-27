from pprint import pprint
import query_engine as q
for title,fn in [
 ('Regression',lambda:q.statistics('temperature',region='Arabian Sea',year=2022,pressure=500)),
 ('Inverse',lambda:q.inverse_query('temperature',0,.1)),
 ('Threshold',lambda:q.advanced_statistics('doxy',conditions=[dict(variable='doxy',op='<',value=20)],year=2022)),
 ('Date and depth range',lambda:q.advanced_statistics('temperature',start_date='2022-01-01',end_date='2022-06-30',depth_min=100,depth_max=500)),
 ('Multiple conditions',lambda:q.advanced_statistics('temperature',conditions=[dict(variable='temperature',op='>',value=20),dict(variable='salinity',op='>',value=35)],depth_min=100,depth_max=500)),
 ('Extreme',lambda:q.extreme_value('temperature',year=2022)),
 ('Ranking',lambda:q.rank_values('temperature',n=5,year=2022))]:
 print('\n',title); r=fn(); pprint({k:v for k,v in r.items() if k!='rows'}); pprint(r.get('rows',[])[:3])
