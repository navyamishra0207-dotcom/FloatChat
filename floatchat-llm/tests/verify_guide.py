import json,sqlite3,re,base64,html
from pathlib import Path
import numpy as np
from plotly.offline import get_plotlyjs
def numbers(a):
    return np.frombuffer(base64.b64decode(a['bdata']),dtype=a['dtype']) if isinstance(a,dict) else np.array(a)
root=Path('reports/guide_test')
ref=json.loads((root/'reference.json').read_text())
cards=[]
calls=0
for n in range(1,6):
    d=json.loads((root/f'{n}.json').read_text(encoding='utf8'))
    r=d['response'];calls+=r['calls']
    assert len(d['graphs'])==int(n<5)
    text=html.escape(r['answer'])
    if n<5:
        assert '10.17882/42182' in text
        g=d['graphs'][0];traces=g['data']
        o=r['result'][0]['outputs'][0];rows=o['rows']
        if n<3:
            assert len(traces)==2
            for trace in traces:
                key=trace['name'].upper().replace(' ','_')
                target=ref['25' if n==1 else '500'][key]
                np.testing.assert_allclose(numbers(trace['y']),target['mean'])
                assert next(x['count'] for x in rows if x['region']==key)==target['size']
            if n==2:assert 'reverses' in text
        elif n==3:
            for row in rows:
                expected=ref['inverse'][row['region']]
                assert row['count']==expected['size']
                np.testing.assert_allclose(row['median'],expected['median'])
            for trace in traces:
                np.testing.assert_allclose(numbers(trace['y']).sum(),100)
        else:
            data=traces[0]
            assert len(numbers(data['x']))==ref['correlation']['size']
            np.testing.assert_allclose(np.corrcoef(numbers(data['x']),numbers(data['y']))[0,1],ref['correlation']['r'])
            assert min(numbers(data['marker']['color']))>200
            assert rows[0]['floats']==ref['correlation']['floats']
        graph=f'<div id="g{n}"></div><script>Plotly.newPlot("g{n}",{json.dumps(traces)},{json.dumps(g["layout"])},{{responsive:true,displaylogo:false}})</script>'
    else:
        graph=''
        db=sqlite3.connect('knowledge_index/search.db')
        def cite(m):
            h=r['sources'][int(m[1])-1]
            assert h['url'].startswith('https://') and h['evidence']
            sources=[x[0] for x in db.execute('select body from docs where source=? and page is ? and url=?',(h['source'],h['page'],h['url']))]
            norm=lambda v:re.sub(r'\W+','',v.lower())
            assert all(any(norm(q) in norm(b) for b in sources) for q in h['evidence'])
            return f'<a href="{h["url"]}#page={h["page"]}">[Source {m[1]}, p. {h["page"]}]</a>'
        assert re.search(r'\[\d+\]',text)
        text=re.sub(r'\[(\d+)\]',cite,text)
        db.close()
    text=re.sub(r'\*\*(.*?)\*\*',r'<strong>\1</strong>',text)
    text=re.sub(r'\[([^\]]+)\]\((https://[^)]+)\)',r'<a href="\2">\1</a>',text)
    text=re.sub(r'(?m)^_(.*)_$',r'<small>\1</small>',text)
    cards.append(f"<article><h2>{n}. {html.escape(d['question'])}</h2><section>{text}</section>{graph}</article>")
head="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>FloatChat · Guide demonstration</title><style>body{max-width:910px;margin:auto;padding:4%;background:#edf5f7;color:#102e45;font:16px/1.5 system-ui}article{margin:24px 0;background:white;border-radius:20px;padding:24px}h2{font-size:1.2rem}section{white-space:pre-line}a,small{color:#046e7d}</style><script>"""+get_plotlyjs()+"""</script><h1>FloatChat · Five questions</h1>Arabian Sea and Bay of Bengal · 2019–2025 · adjusted Argo observations with QC and local checks"""
Path('reports/Guide_demo.html').write_text(head+''.join(cards)+'</html>',encoding='utf8')
print('Verified 5 turns, 4 plots, citations and reference values. Calls:',calls)
