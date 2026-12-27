"""Audit selected final interview outputs and write a reader-friendly report."""
from pathlib import Path
import json,re,sqlite3,duckdb,math
D=Path('reports')
results=json.loads((D/'range_interview.json').read_text(encoding='utf8'))
lines=['# FloatChat | Range and interview review',
'## What was checked',
'All 19 parameters were tested using their available dimensions. The first 19 range checks used direct queries against the prepared data in UTC. These checks compare counts, minimum, median and maximum when observations exist. They verify calculations against the current snapshot and do not independently calibrate sensors or reproduce every derived measurement from raw data.',
'The interview section includes 18 local requests and two live Gemini science answers. Follow-ups refer to their specified parent. The graph in question 11 is displayed in the app. For the science answers each cited excerpt was located in the indexed source. Live wording can vary.',
'## Interview questions']
parents={2:1,4:3,11:10,12:10,14:13}
index=sqlite3.connect('knowledge_index/search.db')
db=duckdb.connect()
db.execute("set timezone='UTC'")
def output(i):return results[str(i)]['response']['result'][0]['outputs'][0]['rows'][0]
count,median=db.execute("""select count(*),median(depth_m) from 'Data/processed/adjusted/prof_checked.parquet'
where region='BAY_OF_BENGAL' and year(time)=2023 and temperature between 20 and 25
and salinity between 34 and 35 and temperature_qc=1 and salinity_qc=1 and pressure_qc=1 and position_qc=1 and time_qc=1
and temperature_spike<>1 and salinity_spike<>1""").fetchone()
assert count==output(5)['count'] and math.isclose(median,output(5)['median'])
assert output(13)['count']==output(14)['count']
assert output(18)['floats']==42 and output(20)['profiles']==716
for n in range(1,21):
    if n in (7,8):
        d=json.loads((D/'interview_ranges'/f'{n:02}.json').read_text(encoding='utf8'))
        q=d['q']
    else:
        d=results[str(n)]
        q=d['question']
    r=d['response']
    lines.append(f'### {n}. {q}')
    if n in parents:lines.append(f'Follow-up to question {parents[n]}.')
    lines.append(r['answer'])
    if n==11:lines.append('Regional bar chart using the measurements in question 10.')
    if n in (7,8):
        ids=set(map(int,re.findall(r'\[(\d+)\]',r['answer'])))
        assert ids
        for j in sorted(ids):
            h=r['sources'][j-1]
            norm=lambda s:re.sub(r'\W+','',s.lower())
            passages=[norm(x[0]) for x in index.execute('select body from docs where source=? and page is ? and url=?',(h['source'],h['page'],h['url']))]
            assert h['evidence'] and all(any(norm(e) in p for p in passages) for e in h['evidence'])
            lines.append(f"Source {j} · [{h['source']}]({h['url']})"+(f" · page {h['page']}" if h.get('page') else ''))
lines.append('## Parameter checks and follow-ups')
checks=json.loads((D/'interval_cases.json').read_text(encoding='utf8'))
assert len(checks)==26
for n,(q,a) in enumerate(checks,1):
    lines.extend([f'### {n}. {q}',a])
(D/'RANGE_REVIEW.md').write_text('\n\n'.join(lines),encoding='utf8')
print('Checked mixed filters, counts, citations and generated the report')
