"""Inventory and availability by region of adjusted A/D levels with good flags."""
import duckdb,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/'Data'/'processed'/'adjusted'
def inventory(extended=False):
    report={}
    with duckdb.connect(config={'threads':3}) as db:
        db.execute("SET TimeZone='UTC'")
        for table,variables in [('prof',['temperature','salinity']),('Sprof',['doxy','chlorophyll','ph','nitrate','bbp700'])]:
            path=ROOT/(table+'.parquet')
            db.read_parquet([str(ROOT/(table+'_checked.parquet')),str(ROOT.parent/'historical'/(table+'_checked.parquet'))] if extended else str(path)).create_view('levels',replace=True)
            report[table]={'rows':db.execute('select count(*) from levels').fetchone()[0]}
            for v in variables:
                rows=db.execute(f"""select region,count(*),count(distinct platform),min(time)::date,max(time)::date,
                min({v}),max({v}),count(distinct date_trunc('month',time)),count(*) filter(where {v}_mode='D')
                from levels where {v}_qc=1 and pressure_qc=1 and position_qc=1 and time_qc=1 and {v} is not null
                group by region order by region""").fetchall()
                report[v]=[dict(zip(['region','count','floats','start','end','min','max','months','delayed'],row)) for row in rows]
                print(v,rows,flush=True)
    ((ROOT.parent/'historical' if extended else ROOT)/'coverage.json').write_text(json.dumps(report,default=str,indent=2))
if __name__=='__main__':
    import sys
    inventory('--extended' in sys.argv)
