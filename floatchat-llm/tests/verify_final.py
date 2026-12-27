from pathlib import Path
import json,duckdb,math
def read(n):return json.loads(Path(f'reports/final_review/{n:02}.json').read_text(encoding='utf8'))['response']
def rows(n):return read(n)['result'][0]['outputs'][0]['rows']
db=duckdb.connect()
db.execute("set threads=2")
db.execute("""create view temp as select * from read_parquet('Data/processed/adjusted/prof_checked.parquet')
where temperature_qc=1 and pressure_qc=1 and time_qc=1 and position_qc=1 and temperature_spike<>1 and
temperature between case when depth_m<=50 then 10 when depth_m<=200 then 5 when depth_m<=500 then 3 else 1 end and 35""")
for n,where,keys in [(1,'depth_m between 20 and 30',['region']),(5,'pressure between 95 and 105',['region','year'])]:
    expected=db.execute('select '+','.join(keys)+',count(*),avg(temperature) from temp where '+where+' group by all').fetchall()
    assert len(expected)==len(rows(n))
    for *group,count,mean in expected:
        row,=[r for r in rows(n) if [r[k] for k in keys]==group]
        assert row['count']==count and math.isclose(mean,row['mean'],rel_tol=1e-6),(row,count,mean)
    print(n,len(expected),'groups verified',flush=True)
assert read(2)['graph_only'] and rows(1)==rows(2)==rows(3)
print('Graph and comparison verified',flush=True)
from unittest.mock import patch
from research import research
from mechanism_check import mechanisms,covered
q=read(6)['query']['science']
with patch('rag.explain',return_value='Gemini could not verify the answer.'):
    body,hits=research(None,q)
    print(body,flush=True)
    assert all(covered(body,p) for p in mechanisms(q).values()) and 'Insufficient' not in body
