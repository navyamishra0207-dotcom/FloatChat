"""Validate citation provenance and replay the saved science conversation in Streamlit."""
from pathlib import Path
from streamlit.testing.v1 import AppTest
import sqlite3,re,json,html,sys
from adjusted_ui import source_label
out=Path('reports')
folder=out/'science_replay'
db=sqlite3.connect('knowledge_index/search.db')
norm=lambda s:re.sub(r'\W+','',s.lower())
items=[]
page=['''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>FloatChat · Science review</title><style>body{font:17px/1.6 system-ui;color:#193447;max-width:800px;margin:auto;padding:5vw}h1{letter-spacing:-1px}h2{font-size:18px;margin-top:36px;background:#ecf6f6;border-radius:15px;padding:14px}a{color:#066c73}summary{cursor:pointer}details{font-size:15px;padding:7px;background:#f4f7fa;border-radius:6px;margin:5px 0}small{color:#406171}blockquote{margin-left:14px;border-left:3px solid #78b4c4;padding:0 14px}</style><h1>FloatChat · Science review</h1><small>Ten live turns with targeted reruns and a local replay of the recorded Gemini output. Expand the numbered references for the evidence and original links. Reference notes paraphrase the linked publications.</small>''']
for n in range(1,11):
 d=json.loads((folder/f'{n:02}.json').read_text(encoding='utf8'))
 items.append(d)
 r=d['response'];answer=r['answer']
 ids=set(map(int,re.findall(r'\[(\d+)\]',answer)))
 assert ids and ids==set(range(1,len(r['sources'])+1)),(n,answer)
 page.append(f'<h2>{n}. {html.escape(d["question"])}</h2>')
 body=re.sub(r'\[(\d+)\]',lambda m:f'<a href="#s{n}-{m[1]}">{m[0]}</a>',html.escape(answer))
 page.append('<p>'+body.replace('\n\n','</p><p>')+'</p>')
 for j,h in enumerate(r['sources'],1):
    docs=[norm(x[0]) for x in db.execute('select body from docs where source=? and url=? and page is ?',(h['source'],h['url'],h['page']))]
    assert h['url'].startswith('https://') and h['evidence'] and all(any(norm(q) in b for b in docs) for q in h['evidence']),(n,h['source'])
    label=source_label(h)+(f" · page {h['page']}" if h.get('page') else '')
    url=h['url']
    if h.get('page') and '.pdf' in url and '#' not in url:url+=f"#page={h['page']}"
    print(n,j,url,flush=True)
    page.append(f'<details id="s{n}-{j}"><summary>[{j}] {html.escape(label)}</summary><a href="{html.escape(url)}">Open original source</a>')
    if h['source'].endswith('-summary.txt'):page.append('<p>Paraphrased reference note</p>')
    page.extend('<blockquote>'+html.escape(q)+'</blockquote>' for q in h['evidence'])
    page.append('</details>')
page.append('</html>')
(out/'Science_conversation.html').write_text('\n'.join(page),encoding='utf8')
print('Citations checked. Calls:',sum(d['live_calls'] for d in items))
a=AppTest.from_file('../app.py',default_timeout=120).run()
a.session_state.messages=items
a.run()
assert not a.exception and not a.error and len(a.chat_message)==20
print('Streamlit replay passed')

