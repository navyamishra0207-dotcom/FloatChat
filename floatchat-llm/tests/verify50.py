"""Verify outputs, counts, dimensions, uncertainty and references independently."""
import numpy as np,json,re,sqlite3,sys
from pathlib import Path
D=Path('reports/audit50')
expected=json.loads((D/'refs.json').read_text())
def test(n,data):
    r=data['response']
    outputs=[o for item in r['result'] for o in item['outputs']]
    if n<=38:
        assert outputs,'missing output'
        if n!=7:assert 'https://' in r['answer'],'no source'
        if n==7:assert r['graph_only'] and data['calls']==0
        fields={}
        for k,v in expected[str(n)]:fields.setdefault('percentile' if k=='p90' else k,[]).append(v)
        for k,values in fields.items():
            actual=[]
            for o in outputs:
                if k in o.get('analysis',{}):actual.append(o['analysis'][k]);continue
                rows=o['rows']
                if o.get('histogram'):rows=rows[:1]
                if not rows and k=='count':actual.append(0)
                for x in rows:
                    if k=='correlation':actual.extend(v for field,v in x.items() if ' vs ' in field)
                    elif k in x:actual.append(x[k])
            np.testing.assert_allclose(sorted(actual),sorted(values),rtol=2e-5,atol=1e-7,err_msg=k)
        if n in (23,24):assert ('90th' if n==23 else 'interquartile') in r['answer'].lower()
        if n==36:assert '700 ±' not in r['answer']
        if n==34:assert '%' in r['answer']
    elif n<=42:
        assert not outputs and r['query'].get('message'),'scope silently assumed'
    else:
        ids=re.findall(r'\[(\d+)\]',r['answer'])
        assert ids,'missing citations'
        db=sqlite3.connect('knowledge_index/search.db')
        try:
            for i in ids:
                h=r['sources'][int(i)-1]
                assert h['url'].startswith('https://') and h['evidence']
                passages=[x[0] for x in db.execute('select body from docs where source=? and page is ? and url=?',(h['source'],h['page'],h['url']))]
                normalize=lambda s:re.sub(r'\W+','',s.lower())
                assert all(any(normalize(q) in normalize(x) for x in passages) for q in h['evidence'])
        finally:db.close()
if __name__=='__main__':
    failed=[];calls=0
    for n in range(1,51):
        try:
            item=json.loads((D/f'{n:02}.json').read_text(encoding='utf8'))
            calls+=item['calls']
            test(n,item)
        except Exception as e:
            print(n,type(e).__name__,str(e)[:135]);failed.append(n)
    print('Failed',failed,'calls',calls)
    if failed:sys.exit(1)
