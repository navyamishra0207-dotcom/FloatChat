import json,sys,sqlite3,re
from pathlib import Path
import numpy as np
D=Path('reports/evaluation')
refs=json.loads((D/'expected.json').read_text())
db=sqlite3.connect('knowledge_index/search.db')
def check(n,r):
    case=r['case']
    response=r['response']
    msg=response['answer']
    outputs=[o for t in response['result'] for o in t['outputs']]
    if n<=25:
        ids=re.findall(r'\[(\d+)\]',msg)
        assert ids,'no citations'
        for i in ids:
            h=response['sources'][int(i)-1]
            assert h['url'].startswith('https://') and h['evidence']
            body=[x[0] for x in db.execute('select body from docs where source=? and page is ? and url=?',(h['source'],h['page'],h['url']))]
            norm=lambda s:re.sub(r'\W+','',s.lower())
            assert all(any(norm(q) in norm(b) for b in body) for q in h['evidence']),'missing passage'
    elif n<=160:
        assert len(outputs)==1 and outputs[0]['variable']==case['v'],'wrong variable'
        t=response['result'][0]['plan']
        assert t['statistic']==case['stat'] and t['regions']==[case['sea']], 'wrong scope'
        assert 'https://' in msg
        o=outputs[0];ref=refs[str(n)]
        for y,val in ref.items():
            if y=='analysis':
                for k,v in val.items():np.testing.assert_allclose(o['analysis'][k],v,atol=1e-6,rtol=2e-5)
                continue
            rows=[x for x in o['rows'] if str(x.get('year',y))==y]
            assert sum(x['count'] for x in rows)==val[0],(y,val[0],rows[0]['count'] if rows else 0)
            if rows and val[1] is not None:np.testing.assert_allclose(rows[0][case['stat']],val[1],rtol=2e-5,atol=1e-7)
            elif rows:assert rows[0][case['stat']] is None
    elif n<=190:
        assert not outputs and response['query'].get('message'), 'expected clarification or refusal'
    else:
        held=json.loads((D/'holdout.json').read_text())
        for op,index,field,expected in held[str(n)]:
            if n==200:
                # The engine may merge the two plans. Verify by basin, independent of output order.
                from analytics import region_name
                basin=['Bay of Bengal','Arabian Sea'][op]
                matched=[row for o in outputs for row in o['rows'] if region_name(row['region'])==basin]
                assert len(matched)==1,basin
                actual=matched[0][field]
            else:actual=outputs[op]['rows'][index][field]
            if isinstance(expected,str):assert actual==expected
            else:np.testing.assert_allclose(actual,expected,rtol=2e-5,atol=1e-7)
    return True
if __name__=='__main__':
    failed=[];calls=0;by={}
    for n in range(1,int(sys.argv[1] if len(sys.argv)>1 else 200)+1):
        try:
            r=json.loads((D/f'{n:03}.json').read_text(encoding='utf8'))
            calls+=r['calls']
            check(n,r)
            by[r['case']['kind']]=by.get(r['case']['kind'],0)+1
        except Exception as e:
            print(n,type(e).__name__,str(e)[:125]);failed.append(n)
    print(by,'failures',failed,'calls',calls)
    if failed:sys.exit(1)
