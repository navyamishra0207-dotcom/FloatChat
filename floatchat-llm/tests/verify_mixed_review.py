"""Verify live citation provenance, replay UI and preserve the actual responses."""
from pathlib import Path
import json,re,sqlite3,html
from streamlit.testing.v1 import AppTest
from adjusted_ui import source_label
from contextlib import closing
root=Path('reports/mixed_review')
read=lambda name: json.loads((root/name).read_text(encoding='utf8'))
science=[read(f'{i:02}.json') for i in range(1,12)]
numeric=read('numerical.json')
assert len(numeric)==25
def render(s):
    s=html.escape(s)
    s=re.sub(r'\*\*(.+?)\*\*',r'<strong>\1</strong>',s)
    s=re.sub(r'\[([^\]]+)\]\((https://[^)]+)\)',r'<a href="\2">\1</a>',s)
    s=re.sub(r'(?m)^_(.+)_$',r'<i>\1</i>',s)
    return s.replace('\n','<br>')
page=['''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>FloatChat review</title>
<style>body{max-width:810px;margin:auto;padding:4vw;font:17px/1.6 system-ui;color:#153a48;background:#f5f9fa}h1{font-size:2.3rem;letter-spacing:-.04em}h2{margin-top:3rem}h3{font-size:1rem;color:#14716b}article{padding:1.3rem;background:white;border-radius:16px;margin-bottom:1rem;border:1px solid #dfe9eb}summary,a{color:#106a83;cursor:pointer}summary{font-weight:600}details,small,i{font-size:.92rem}blockquote{margin-left:0;padding-left:1rem;border-left:3px solid #3c959f}</style>
<h1>FloatChat review</h1><p>Recorded app replies from two conversations, including targeted reruns. The science conversation uses Gemini and source-linked notes. Expand references to see the indexed evidence. Notes paraphrase their linked publications.</p><p><a href="#calculations">Jump to numerical checks</a></p>''']
with closing(sqlite3.connect('knowledge_index/search.db')) as db:
    for label,items in [('Science and mixed questions',science),('Numerical questions and clarification',numeric)]:
        if items is numeric:page.append('<p id="calculations">The first 20 turns were checked against the adjusted files using pandas. The last five test missing units, limits and unsupported units. These are observation-weighted samples.</p>')
        page.append(f'<h2>{label}</h2>')
        for i,item in enumerate(items,1):
            r=item['response']
            refs=r['sources']
            ids=set(map(int,re.findall(r'\[(\d+)\]',r['answer'])))
            if items is science and i!=9:assert ids,(i,r['answer'])
            assert ids==set(range(1,len(refs)+1))
            if r['result'] and not r.get('graph_only'):assert '10.17882/42182' in r['answer']
            page.append(f'<article><h3>{i}. {html.escape(item["question"])}</h3><p>{render(r["answer"])}</p>')
            for j,h in enumerate(refs,1):
                assert h['url'].startswith('https://') and h['evidence']
                docs=[' '.join(b.split()) for b, in db.execute('select body from docs where source=? and url=? and page is ?',(h['source'],h['url'],h['page']))]
                for q in h['evidence']:assert any(' '.join(q.split()) in b for b in docs),(i,j,q)
                url=h['url']
                if h['page'] and '.pdf' in url and '#' not in url:url+=f"#page={h['page']}"
                page.append(f'<details><summary>[{j}] {html.escape(source_label(h))}</summary><a href="{html.escape(url)}">Read original</a>')
                if h['source'].endswith('-summary.txt'):page.append(' · Reference note')
                for q in h['evidence']:page.append(f'<blockquote>{html.escape(q)}</blockquote>')
                page.append('</details>')
            page.append('</article>')
page.append('</html>')
Path('reports/FloatChat_review.html').write_text('\n'.join(page),encoding='utf8')
print('Provenance passed',flush=True)
a=AppTest.from_file('../app.py',default_timeout=200).run()
for batch in [science,numeric[:12],numeric[12:]]:
    a.session_state.messages=batch
    a.run()
    assert not a.exception and not a.error and len(a.chat_message)==2*len(batch)
    print('Rendered',len(batch),'turns',len(a.get('plotly_chart')),'charts',flush=True)
    if batch[0] is numeric[0]:
        assert len(a.get('plotly_chart'))==10
        chart=json.loads(a.get('plotly_chart')[3].proto.spec)
        assert len(chart['data'])==2 and all(t['x']==['200 ± 5 m','500 ± 5 m'] for t in chart['data']),[t['x'] for t in chart['data']]
