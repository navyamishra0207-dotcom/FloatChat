from pathlib import Path
import numpy as np
import pandas as pd
import xarray as xr
import gsw

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'Data' / 'processed'
OUT.mkdir(parents=True, exist_ok=True)
REGIONS = ['BAY_OF_BENGAL', 'ARABIAN_SEA']
KEYS = ['platform', 'cycle']

def find_file(folder, region, year):
    files = [p for p in folder.glob('*.nc') if region.lower() in p.stem.lower().replace('-', '_').replace(' ', '_') and str(year) in p.stem]
    if len(files) != 1:
        raise ValueError(f'Expected one file for {region} {year} in {folder}, found {len(files)}')
    return files[0]

def clean(path, source, region, year):
    mapping = {'platform':'PLATFORM_NUMBER','cycle':'CYCLE_NUMBER','pressure':'PRES','temperature':'TEMP','salinity':'PSAL'} if source == 'INCOIS' else {'platform':'platform_number','cycle':'cycle_number','pressure':'pres','doxy':'doxy'}
    mapping.update({k:k for k in ['time','latitude','longitude']})
    with xr.open_dataset(path, mask_and_scale=True) as ds:
        df = pd.DataFrame({k:ds[v].values for k,v in mapping.items()})
        units = {k: str(ds[v].attrs.get('units','unknown')) for k,v in mapping.items() if k in ['pressure','temperature','salinity','doxy']}
    raw = len(df)
    df['time'] = pd.to_datetime(df['time'], errors='coerce', utc=True)
    for c in df.columns.difference(['time']):
        df[c] = pd.to_numeric(df[c], errors='coerce').replace([np.inf,-np.inf],np.nan)
    valid = df.platform.gt(0) & df.platform.mod(1).eq(0) & df.cycle.ge(0) & df.cycle.mod(1).eq(0) & df.latitude.between(-90,90) & df.longitude.between(-180,360) & df.pressure.between(-5,12000) & df.time.notna()
    df = df.loc[valid].copy()
    invalid_metadata = raw-len(df)
    df['longitude'] = (df.longitude+180)%360-180
    # Broad screening limits, not official Argo QC. Keep valid companion variables.
    limits = {'temperature':(-5,45),'salinity':(0,50),'doxy':(0,1000)}
    variables = [c for c in limits if c in df]
    invalid_values = {}
    for c in variables:
        # Oxygen upper limit assumes micromol/kg; do not silently apply it to unknown units.
        if c == 'doxy' and not ('mol' in units[c].lower() and 'kg' in units[c].lower()):
            bad = df[c].notna() & df[c].lt(0)
        else:
            bad = df[c].notna() & ~df[c].between(*limits[c])
        invalid_values[c] = int(bad.sum())
        df.loc[bad,c] = np.nan
    before = len(df)
    df = df.dropna(subset=variables, how='all')
    empty = before-len(df)
    before = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    duplicates = before-len(df)
    df['platform'] = df.platform.astype('int64')
    df['cycle'] = df.cycle.astype('int64')
    df['region'] = region
    df['year'] = df.time.dt.year
    df['source_file'] = path.name
    df['depth_m'] = -gsw.z_from_p(df.pressure.to_numpy(),df.latitude.to_numpy())
    report = dict(region=region,file_year=year,source=source,raw_rows=raw,invalid_metadata=invalid_metadata,empty_measurements=empty,duplicates=duplicates,clean_rows=len(df),**{f'invalid_{k}':v for k,v in invalid_values.items()},**{f'unit_{k}':v for k,v in units.items()})
    return df,report

def match(inc,dox):
    # Candidate pairs must pass ALL checks before selection. Greedy one-to-one,
    # smallest pressure difference first; not a maximum-cardinality assignment.
    ig = inc.groupby(KEYS).indices
    dg = dox.groupby(KEYS).indices
    pairs=[]
    for key in ig.keys() & dg.keys():
        a=inc.iloc[ig[key]].sort_values('pressure')
        b=dox.iloc[dg[key]]
        p=a.pressure.to_numpy()
        candidates=[]
        for j,r in b.iterrows():
            lo=np.searchsorted(p,r.pressure-1,'left'); hi=np.searchsorted(p,r.pressure+1,'right')
            if lo==hi: continue
            sub=a.iloc[lo:hi]
            dt=(sub.time-r.time).abs().dt.total_seconds()/3600
            lat=(sub.latitude-r.latitude).abs()
            lon=((sub.longitude-r.longitude+180)%360-180).abs()
            ok=(dt<=24)&(lat<=.01)&(lon<=.01)
            for i in sub.index[ok]:
                candidates.append((abs(float(inc.at[i,'pressure'])-r.pressure),float(dt.loc[i]),int(i),int(j)))
        used_i=set(); used_j=set()
        for delta,dt,i,j in sorted(candidates):
            if i not in used_i and j not in used_j:
                pairs.append((i,j,delta,dt)); used_i.add(i); used_j.add(j)
    return pd.DataFrame(pairs,columns=['i','j','pressure_diff','time_diff_hours'])

def master(inc,dox,pairs):
    a=inc.copy(); b=dox.copy()
    a['doxy']=np.nan; a['doxy_pressure']=np.nan; a['doxy_time']=pd.NaT
    a['doxy_time']=pd.to_datetime(a.doxy_time,utc=True)
    a['doxy_latitude']=np.nan; a['doxy_longitude']=np.nan
    a['doxy_source_file']=None; a['pressure_diff']=np.nan; a['time_diff_hours']=np.nan
    a['match_status']='INCOIS_ONLY'
    if len(pairs):
        i=pairs.i.to_numpy(); j=pairs.j.to_numpy()
        for target,src in [('doxy','doxy'),('doxy_pressure','pressure'),('doxy_time','time'),('doxy_latitude','latitude'),('doxy_longitude','longitude'),('doxy_source_file','source_file')]:
            a.loc[i,target]=b.loc[j,src].array
        a.loc[i,'pressure_diff']=pairs.pressure_diff.to_numpy()
        a.loc[i,'time_diff_hours']=pairs.time_diff_hours.to_numpy()
        a.loc[i,'match_status']='MATCHED'
    b=b.drop(index=pairs.j.to_numpy() if len(pairs) else [])
    b['match_status']='DOXY_ONLY'
    b['doxy_pressure']=b.pressure; b['doxy_time']=b.time
    b['doxy_latitude']=b.latitude; b['doxy_longitude']=b.longitude
    b['doxy_source_file']=b.source_file
    result=pd.concat([a,b],ignore_index=True)
    assert len(result)==len(inc)+len(dox)-len(pairs)
    assert result.doxy.notna().sum()==dox.doxy.notna().sum()
    return result

def main():
    reports=[]; matches=[]; inc_parts=[]; dox_parts=[]; master_parts=[]
    for region in REGIONS:
        for year in range(2019,2026):
            print(f'Processing {region} {year}',flush=True)
            inc,ri=clean(find_file(ROOT/'Data'/'incois_argo_data',region,year),'INCOIS',region,year)
            dox,rd=clean(find_file(ROOT/'Data'/'doxy_data',region,year),'DOXY',region,year)
            pairs=match(inc,dox)
            combined=master(inc,dox,pairs)
            reports.extend([ri,rd]); matches.append(dict(region=region,file_year=year,incois_rows=len(inc),doxy_rows=len(dox),matched_rows=len(pairs),master_rows=len(combined)))
            inc_parts.append(inc); dox_parts.append(dox); master_parts.append(combined)
            print(f'  Clean INCOIS: {len(inc):,} | Clean DOXY: {len(dox):,} | Matched: {len(pairs):,}',flush=True)
    for name,parts in [('incois_clean',inc_parts),('doxy_clean',dox_parts),('master_argo',master_parts)]:
        df=pd.concat(parts,ignore_index=True)
        df.to_parquet(OUT/f'{name}.parquet',index=False,compression='snappy')
        print(f'{name}: {len(df):,} rows')
        del df
    pd.DataFrame(reports).to_csv(OUT/'cleaning_report.csv',index=False)
    pd.DataFrame(matches).to_csv(OUT/'matching_report.csv',index=False)
    print(f'Completed. Outputs: {OUT}')

if __name__=='__main__':
    main()
