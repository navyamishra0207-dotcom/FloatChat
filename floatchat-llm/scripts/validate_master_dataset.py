from pathlib import Path
import pandas as pd
import numpy as np
import pyarrow.parquet as pq

DATA = Path(__file__).resolve().parents[1] / 'Data' / 'processed'

def main():
    frames = {}
    for name in ['incois_clean', 'doxy_clean', 'master_argo']:
        path = DATA / f'{name}.parquet'
        df = pd.read_parquet(path)
        frames[name] = df
        print(f'\n{name}: {df.shape}, {path.stat().st_size/1024**2:.2f} MiB')
        print(df.dtypes)
        print('Missing values:\n', df.isna().sum())
        print('Duplicate rows:', df.duplicated().sum())
        cols = [c for c in ['pressure','depth_m','temperature','salinity','doxy'] if c in df]
        print(df[cols].describe())
        print('Coverage:\n', df.groupby('region').time.agg(['min','max','count']))
    a,b,m = (frames[k] for k in ['incois_clean','doxy_clean','master_argo'])
    matched = m[m.match_status.eq('MATCHED')]
    print('\nMATCH STATUS\n', m.match_status.value_counts())
    print('Complete four-variable rows:', m[['pressure','temperature','salinity','doxy']].notna().all(axis=1).sum())
    checks = {}
    checks['Row accounting'] = len(m)==len(a)+len(b)-len(matched)
    checks['INCOIS accounting'] = m.match_status.isin(['MATCHED','INCOIS_ONLY']).sum()==len(a)
    checks['DOXY accounting'] = m.match_status.isin(['MATCHED','DOXY_ONLY']).sum()==len(b)
    checks['Known statuses'] = m.match_status.isin(['MATCHED','INCOIS_ONLY','DOXY_ONLY']).all()
    for col,source in [('temperature',a),('salinity',a),('doxy',b)]:
        x=np.sort(m[col].dropna().to_numpy()); y=np.sort(source[col].dropna().to_numpy())
        checks[f'{col} values preserved'] = np.array_equal(x,y)
    diffs = {'pressure':(matched.pressure-matched.doxy_pressure).abs(), 'time':(matched.time-matched.doxy_time).abs().dt.total_seconds()/3600, 'latitude':(matched.latitude-matched.doxy_latitude).abs(), 'longitude':((matched.longitude-matched.doxy_longitude+180)%360-180).abs()}
    for (name,d),limit in zip(diffs.items(),[1,24,.01,.01]):
        bad = (~d.le(limit+1e-9)).sum()
        print(f'{name} matching violations: {bad}')
        checks[f'{name} tolerance'] = bad==0
    checks['Valid coordinates'] = (m.latitude.between(-90,90)&m.longitude.between(-180,180)).all()
    report=pd.read_csv(DATA/'cleaning_report.csv')
    print('\nSOURCE UNITS (verify before analysis)')
    units_ok=True
    for col in ['unit_pressure','unit_temperature','unit_salinity','unit_doxy']:
        values=report[col].dropna().astype(str).str.strip().unique() if col in report else []
        print(col, list(values))
        if len(values)!=1 or str(values[0]).lower() in ['unknown','']: units_ok=False
    print('Unit labels consistent:', units_ok, '(not proof of scientific equivalence)')
    print('\nVALIDATION RESULTS')
    for k,v in checks.items(): print(f'{"PASS" if v else "FAIL"}: {k}')
    pd.DataFrame([{'check':k,'passed':bool(v)} for k,v in checks.items()]).to_csv(DATA/'validation_report.csv',index=False)
    print('Structural validation:', 'PASS' if all(checks.values()) else 'FAIL')
    print('QC flags unavailable; partial INCOIS 2025 coverage. Review units manually.')
    if not all(checks.values()): raise SystemExit(1)

if __name__=='__main__': main()
