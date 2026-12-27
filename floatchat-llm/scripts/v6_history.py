"""Build only earlier adjusted profiles. Publish partitions only with all inputs present."""
from v6_sources import DATA,HIST,digest
from build_adjusted import extract,cache
from prepare_adjusted import annotate
from build_science import derive,diagnostics
import pyarrow as pa, pyarrow.parquet as pq
import json,sys,numpy as np,pandas as pd

def inventory():
    for name,kind in [('ar_index_global_prof','prof'),('argo_synthetic-profile_index','Sprof')]:
        files={}
        for df in pd.read_csv(cache/(name+'.txt.gz'),comment='#',chunksize=200000,dtype={'date':str},encoding_errors='replace',usecols=['file','date','latitude','longitude']):
            valid=df.date.between('20050101','20190101')&df.latitude.ge(5)&df.longitude.between(50,96)&(df.latitude.le(23)|(df.longitude.lt(78)&df.latitude.le(25)))
            for path in df.loc[valid,'file'].unique():
                dac,wmo=path.split('/')[:2]
                if wmo.isdigit() and dac.isalnum():files[f'{wmo}_{kind}.nc']=f'dac/{dac}/{wmo}/{wmo}_{kind}.nc'
        HIST.mkdir(exist_ok=True)
        (HIST/(kind+'.json')).write_text(json.dumps(files,indent=1))

def build(kind):
    stage=DATA/'processed'/'historical'
    stage.mkdir(exist_ok=True)
    files=json.loads((HIST/(kind+'.json')).read_text())
    tmp=HIST/'parts'
    tmp.mkdir(exist_ok=True)
    groups={kind+'_checked':[],kind+'_derived':[]}
    if kind=='prof':groups['diagnostics']=[]
    failures={}
    for i,name in enumerate(files):
        p=cache/name
        if not p.exists():p=HIST/name
        if not p.exists() or not p.with_suffix('.nc.json' if p.parent==HIST else '.json').exists():
            failures[name]='missing'
            continue
        try:
            key=digest(p)
            if p.parent==HIST and key!=json.loads(p.with_suffix('.nc.json').read_text())['sha256']:raise ValueError('checksum')
            marker=tmp/(key+'.json')
            if not marker.exists():
                d=extract(p,2005,2018)
                made=[]
                if d is not None:
                    if d.duplicated(['platform','profile_index','level_index']).any():raise ValueError('duplicate level')
                    table=annotate(pa.Table.from_pandas(d,preserve_index=False))
                    def emit(group,table):
                        part=tmp/(key+'_'+group+'.parquet')
                        pq.write_table(table,part,compression='zstd')
                        made.append(group)
                    emit(kind+'_checked',table)
                    derived=derive(table.to_pandas(),kind=='Sprof')
                    emit(kind+'_derived',pa.Table.from_pandas(derived,preserve_index=False))
                    if kind=='prof':
                        frames=[x for flag in [True,False] if (x:=diagnostics(derived,flag)) is not None]
                        if frames:emit('diagnostics',pa.Table.from_pandas(pd.concat(frames),preserve_index=False))
                marker.write_text(json.dumps(made))
            for group in json.loads(marker.read_text()):groups[group].append(tmp/(key+'_'+group+'.parquet'))
        except Exception as exc:failures[name]=str(exc)[:140]
        if i%75==0:print(kind,i,len(failures),flush=True)
    (HIST/(kind+'_build_errors.json')).write_text(json.dumps(failures))
    if failures:
        print(kind,len(failures),list(failures.items())[:4],flush=True)
        return False
    for group,parts in groups.items():
        out=stage/(group+'.parquet')
        temp=out.with_suffix('.building')
        schema=pq.read_schema(DATA/'processed'/'adjusted'/out.name)
        with pq.ParquetWriter(temp,schema,compression='zstd') as dest:
            for part in parts:
                t=pq.read_table(part)
                dest.write_table(t.select(schema.names).cast(schema))
        print(group,pq.ParquetFile(temp).metadata.num_rows,flush=True)
        temp.replace(out)
    return True

if __name__=='__main__':
    if 'inventory' in sys.argv:inventory()
    else:
        if not all([build(k) for k in ['Sprof','prof']]):sys.exit(1)
