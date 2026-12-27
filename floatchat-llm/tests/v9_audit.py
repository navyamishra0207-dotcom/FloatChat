"""Release gates for critical regressions. Run after v9_check.py replay_final and v9_live.py."""
import json,sys,re,hashlib
from pathlib import Path

def read(f):
    return [json.loads(line) for line in f.read_text(encoding='utf8').splitlines()]

def replay():
    tests=read(Path('reports/V9_replay_final.jsonl'))
    assert len(tests)==69 and not any(row.get('calls') or row.get('error') for row in tests)
    rows={row['id']:row for row in tests}
    def task(k):return rows[k]['query']['tasks'][0]
    def answer(k):return rows[k]['answer']
    assert task('deep1')['group_by']==['region','month']
    assert task('deep5')['variables']==['salinity'] and task('deep5')['weighting']=='profile'
    assert '138.51' in answer('deep6') and '78 profiles' in answer('deep6')
    assert task('deep7')['months']==[1]
    assert '163.11' in answer('deep8') and '138.71' in answer('deep8')
    assert 'No shared calendar months' in answer('extra5') and 'higher' not in answer('extra5')
    assert 'ranking depends' in answer('deep14')
    assert task('deep16')['months']==[3] and task('deep16')['start'].startswith('2020')
    assert task('deep17')['minimum_floats']==4
    assert task('deep21')['group_by']==['region','platform']
    assert 'conductivity' in answer('deep23')
    assert task('deep26')['transform']=='trend'
    assert 'time of day' in answer('deep37')
    assert task('extra11')['weighting']=='float'
    assert 'eligible samples' in answer('extra14')
    assert '0.582' in answer('correlation1') and '-0.681' in answer('correlation2')
    assert not any('Gemini is unavailable' in r['answer'] for r in tests)
    print('69 audited turns, critical scope, rendering and routing gates passed')

def live(path):
    tests=read(path)
    assert len(tests)==10
    for row in tests:
        r=row['response']
        if r.get('graph_only'):
            assert r['calls']==0
            continue
        assert r['sources'],row['key']
        for i,h in enumerate(r['sources'],1):
            assert '['+str(i)+']' in r['answer'] and h.get('url') and h['evidence'],row['key']
            for s in h['evidence']:
                assert ' '.join(s.lower().split()) in ' '.join(h['text'].lower().split()),row['key']
    print('10 live-enabled turns, citations and saved evidence spans passed')
if __name__=='__main__':
    if len(sys.argv)>1:live(Path(sys.argv[1]))
    else:replay()
