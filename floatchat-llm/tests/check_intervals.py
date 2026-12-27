"""End-to-end range checks and direct reference queries on the prepared snapshot."""
from types import SimpleNamespace
from conversation_engine import Conversation
from assistant_engine import answer
from analytics import ROOT
from pathlib import Path
import json,duckdb,math,qc_policy
cases=[
('temperature','temperature','10 to 20 °C',10,20),
('salinity','salinity','34 and 35 PSU',34,35),
('doxy','dissolved oxygen','5-20 µmol/kg',5,20),
('chlorophyll','chlorophyll-a','0.1 and 0.5 mg/m³',.1,.5),
('ph','pH','7.7–8.1',7.7,8.1),
('nitrate','nitrate','10 to 30 umol/kg',10,30),
('bbp700','particle backscatter at 700 nm','0.0001–0.001 m⁻¹',.0001,.001),
('ct','conservative temperature','15-23 degrees',15,23),
('sigma0','potential density anomaly','23 and 27 kg/m³',23,27),
('oxygen_sat','oxygen saturation','20% and 80%',20,80),
('aou','apparent oxygen utilization','100-250 µmol/kg',100,250),
('mld','mixed layer depth','10-60 m',10,60),
('thermocline','thermocline depth','30–200 m',30,200),
('halocline','halocline depth','30–200 m',30,200),
('pycnocline','pycnocline depth','30–200 m',30,200),
('heat100','upper 100 m heat content','8-14 GJ/m²',8,14),
('sst','NOAA SST','25 to 30 °C',25,30),
('pressure','pressure','100-150 dbar',100,150),
('depth_m','depth','50 to 100 m',50,100)]
def bot():return SimpleNamespace(conversation=Conversation(),calls=0)
def main():
    qc_policy.adjusted.set(True)
    db=duckdb.connect(config={'threads':2})
    print(db.execute("select current_setting('TimeZone'),typeof(time) from read_parquet(?) limit 1",[str(ROOT/'prof_checked.parquet')]).fetchone(),flush=True)
    db.execute("set timezone='UTC'")
    records=[]
    failures=[]
    def ask(b,q):
        r=answer(b,q)
        assert r['calls']==0
        records.append((q,r['answer']))
        return r
    for i,(v,name,interval,lo,hi) in enumerate(cases):
        diag=11<=i<17
        q=(('How many readings of ' if diag else 'At what pressures is ' if i==18 else 'At what depths is ')+name+' between '+interval+' in the Arabian Sea in 2024?')
        try:
            r=ask(bot(),q)
            result=r['result'][0]
            o=result['outputs'][0]
            assert o['variable']==v and result['plan']['regions']==['Arabian Sea']
            row=o['rows'][0] if o['rows'] else {'count':0}
            table='diagnostics' if diag else ('Sprof' if i in [2,3,4,5,6,9,10] else 'prof')+('_derived' if i in range(7,11) else '_checked')
            filters=['pressure_qc=1','time_qc=1','position_qc=1']
            if diag:filters+=['screened']
            for field in (['temperature','salinity']+(['doxy'] if i in [9,10] else []) if i in range(7,11) else [] if diag or i>=17 else [v]):
                filters.append(field+'_qc=1')
                if field=='temperature':filters+=['temperature_spike<>1','temperature between case when depth_m<=50 then 10 when depth_m<=200 then 5 when depth_m<=500 then 3 else 1 end and 35']
                if field=='salinity':filters+=['salinity_spike<>1','salinity between 20 and 42']
            src=f"'{ROOT.as_posix()}/{table}.parquet'"
            if v=='sst':
                src=f"(select region,time, sum(sst*cos(radians(latitude)))/sum(cos(radians(latitude))) as sst from '{ROOT.as_posix()}/ersst.parquet' where sst is not null group by region,time)"
                filters=['true']
            coord=v if diag else 'pressure' if i==18 else 'depth_m'
            expected=db.execute(f"select count(*),min({coord}),median({coord}),max({coord}) from {src} where region='ARABIAN_SEA' and year(time)=2024 and {v}>=? and {v}<=? and "+' and '.join(filters),[lo,hi]).fetchone()
            for k,x in zip(['count','minimum','median','maximum'],expected):
                if x is not None:assert math.isclose(x,row[k],rel_tol=1e-6,abs_tol=1e-7),(k,x,row[k])
            if not diag and row['count']:assert sum(b['count'] for b in o['histogram'])==row['count']
            print(v,row['count'],flush=True)
        except Exception as e:
            print(v,type(e).__name__,str(e)[:110],flush=True);failures.append(v)
    b=bot()
    for q in ['What depths have salinity between 34 and 36 PSU in the Arabian Sea in 2023?', 'What about the Bay of Bengal?', 'And in 2024?', 'Use pressure instead', 'Now 32 to 34 PSU','Graph that', 'Compare both seas']:
        try:
            r=ask(b,q)
            t=r['result'][0]['plan']
            print(q,t['regions'],t['start'],t['output'],t['bounds'],flush=True)
        except Exception as e:print(q,str(e)[:130]);failures.append(q)
    Path('reports/interval_cases.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf8')
    assert not failures,failures
if __name__=='__main__':main()
