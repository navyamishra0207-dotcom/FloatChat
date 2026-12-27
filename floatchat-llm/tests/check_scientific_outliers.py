from pathlib import Path
import pandas as pd

DATA = Path(__file__).resolve().parents[1] / 'Data' / 'processed'
# Provisional regional screening limits, NOT official Argo QC.
LIMITS = {'temperature': (0, 35), 'salinity': (20, 42)}

def main():
    df = pd.read_parquet(DATA / 'incois_clean.parquet')
    summaries = []
    flagged = []
    for variable, (low, high) in LIMITS.items():
        valid = df[variable].notna()
        bad = valid & ~df[variable].between(low, high)
        rows = df.loc[bad].copy()
        rows['flagged_variable'] = variable
        rows['flag_reason'] = rows[variable].map(lambda x: 'below screening limit' if x < low else 'above screening limit')
        flagged.append(rows)
        print(f'\n{variable.upper()} — screening range {low} to {high}')
        print(f'Available: {valid.sum():,}; flagged: {bad.sum():,}; missing: {(~valid).sum():,}')
        print('Most affected floats (flagged measurement counts):')
        print(rows.groupby(['region','platform']).size().sort_values(ascending=False).head(15))
        for (region, year), group in df.groupby(['region','year']):
            s = group[variable].dropna()
            kept = s[s.between(low, high)]
            summaries.append(dict(variable=variable,region=region,year=year,available=len(s),flagged=len(s)-len(kept),flagged_pct=100*(len(s)-len(kept))/len(s) if len(s) else None,mean_before=s.mean(),mean_after=kept.mean(),median_before=s.median(),median_after=kept.median()))
    summary = pd.DataFrame(summaries)
    print('\nREGIONAL AND YEARLY IMPACT\n',summary.to_string(index=False))
    print('\nARABIAN SEA SALINITY — 2022, 95–105 dbar')
    s = df.loc[df.region.eq('ARABIAN_SEA') & df.year.eq(2022) & df.pressure.between(95,105),'salinity'].dropna()
    kept = s[s.between(*LIMITS['salinity'])]
    print(f'Before: count={len(s)}, mean={s.mean():.4f}, median={s.median():.4f}')
    print(f'After screening: count={len(kept)}, mean={kept.mean():.4f}, median={kept.median():.4f}')
    print(f'Zero salinity readings in query: {s.eq(0).sum()}')
    all_flags = pd.concat(flagged, ignore_index=True)
    all_flags.to_csv(DATA/'scientific_outliers.csv',index=False)
    summary.to_csv(DATA/'outlier_summary.csv',index=False)
    profiles = all_flags.groupby(['flagged_variable','region','year','platform','cycle']).size().rename('flagged_count').reset_index().sort_values('flagged_count',ascending=False)
    profiles.to_csv(DATA/'outlier_profiles.csv',index=False)
    print('\nMost affected profiles:\n',profiles.head(20).to_string(index=False))
    print('\nReports saved. Original Parquet files unchanged.')
    print('Flags are provisional; low salinity may be genuine near freshwater inputs. Review profiles and source QC before exclusion.')

if __name__ == '__main__':
    main()
