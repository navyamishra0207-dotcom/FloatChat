from fetch_qc import *
def inventory():
    files={}
    for name,kind in [('ar_index_global_prof','prof'),('argo_synthetic-profile_index','Sprof')]:
        index=cache/(name+'.txt.gz')
        if not index.exists():index.write_bytes(get(index.name).content)
        for df in pd.read_csv(cache/(name+'.txt.gz'),comment='#',chunksize=150000,dtype={'date':str},encoding_errors='replace'):
            mask=df.date.between('20190101','20260101') & df.latitude.ge(5)&df.longitude.between(50,96)&(df.latitude.le(23)|(df.longitude.lt(78)&df.latitude.le(25)))

            for f in df.loc[mask,'file'].unique():
                dac,wmo=f.split('/')[:2]
                if wmo.isdigit() and dac.isalnum():files[f'{wmo}_{kind}.nc']=f'dac/{dac}/{wmo}/{wmo}_{kind}.nc'
    return files
if __name__=='__main__':
    files=inventory()
    with cf.ThreadPoolExecutor(4) as pool:
        list(pool.map(save,files.values()))
    missing=[n for n in files if not (cache/n).exists()]
    if missing:raise RuntimeError(missing)
    (cache/'regional_files.json').write_text(json.dumps(files,indent=2))
    for k in ['prof','Sprof']:
        names=[n for n in files if n.endswith('_'+k+'.nc')]
        print(k,len(names),sum(not (cache/n).exists() for n in names))
