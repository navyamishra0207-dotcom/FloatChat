"""Compare screening candidates without adopting or modifying data."""
import pandas as pd
import query_engine as q

df=pd.read_parquet(q.DATA/'incois_clean.parquet',columns=['temperature','salinity','depth_m','pressure','platform','cycle','region','year','time'])
old=~df.temperature.between(0,35)
target=q.bad_measurement(df,'temperature')
proposed=q.candidate_depth_flags(df)
extra=proposed & ~target
print('Total:',len(df),'V2 flagged:',int(old.sum()),'V3.1 flagged:',int(target.sum()),'Depth-aware candidate flagged:',int(proposed.sum()),'Additional candidate flags:',int(extra.sum()))
print('Candidate-only flags by depth:')
print(pd.cut(df.loc[extra,'depth_m'],[-float('inf'),50,200,500,1000,float('inf')]).value_counts(sort=False))
print('Candidate-only flags by region/year:')
print(df.loc[extra].groupby(['region','year']).size())
print('Candidate-only temperature summary:')
print(df.loc[extra,'temperature'].describe())
print('Most affected floats:')
print(df.loc[extra].groupby('platform').size().nlargest(20))
path=q.DATA/'candidate_depth_screening_audit.csv'
df.loc[extra].to_csv(path,index=False)
print('Candidate-only records saved:',path)
print('Candidate thresholds remain DISABLED; inspect records and neighboring profile measurements before adoption.')
