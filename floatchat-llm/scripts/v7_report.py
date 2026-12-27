"""Build readable records from actual outputs, without calling Gemini."""
from pathlib import Path
import json,sqlite3,re
from collections import Counter
from contextlib import closing
root=Path(__file__).resolve().parents[1]
reports=root/'reports'
def get(name):
    return json.loads((reports/name).read_text(encoding='utf8'))
def save(name,body):
    (reports/name).write_text('\n\n'.join(body)+'\n',encoding='utf8')
lines=['# V6 and V7 offline answers','Both runs used the same stored data, local checks and note library. Each turn was independent. The before and after texts are verbatim.']
for n,((q,a),(q2,b)) in enumerate(zip(get('V7_BASELINE.json'),get('V7_AFTER_FINAL.json'),strict=True),1):
    assert q==q2
    lines.extend([f'## {n}. {q}','**V6**',a,'**V7**',b])
save('V7_BEFORE_AFTER.md',lines)
lines=['# Actual responses from the adjusted FloatChat application',
       'These are development runs in order, including early weaknesses. Later rechecks of the same question are listed separately. The first run labels each independent chat. No reply was manually rewritten.']
audit={}
with closing(sqlite3.connect((root/'knowledge_index/search.db').as_uri()+'?mode=ro',uri=True)) as db:
    cache={}
    for file in sorted(reports.glob('V7_*.jsonl'),key=lambda f:f.stat().st_mtime):
        rows=[json.loads(line) for line in file.read_text(encoding='utf8').splitlines()]
        lines.append('## '+file.name)
        total=0
        missing=[]
        for i,x in enumerate(rows,1):
            r=x['response']
            lines.extend([f"### Chat {x['chat']} · Turn {i} · {r['calls']} Gemini calls",f"**{x['q']}**",r['answer']])
            if {int(v) for v in re.findall(r'\[(\d+)\]',r['answer'])}!=set(range(1,len(r['sources'])+1)):missing.append([i,'numbering'])
            for h in r['sources']:
                key=h['source'],h['page'],h['url']
                if key not in cache:
                    cache[key]=[' '.join(body.split()) for body, in db.execute('select body from docs where source=? and page is ? and url=?',key)]
                for e in h['evidence']:
                    total+=1
                    if not any(' '.join(e.split()) in body for body in cache[key]):missing.append([i,h['source']])
        audit[file.name]=dict(turns=len(rows),calls=sum(x['response']['calls'] for x in rows),excerpts=total,issues=missing)
lines.append('## Numerical and combined examples from the offline baseline comparison')
for q,a in get('V7_AFTER_FINAL.json'):
    if 'noaa.gov' in a or '10.17882/42182' in a:lines.extend([f'**{q}**',a])
save('V7_ACTUAL_RESPONSES.md',lines)
results=get('V7_TEST_RESULTS.json')
stats=dict(live=audit,offline=Counter(r['case']['category'] for r in results),offline_flags=sum(bool(r['errors']) for r in results),
           holdout_first_pass=sum(x['passed'] for x in get('V7_HOLDOUT.json')),holdout_repeat=sum(x['passed'] for x in get('V7_HOLDOUT.repeat.json')))
(reports/'V7_AUDIT.json').write_text(json.dumps(stats,indent=2))
print(stats)

