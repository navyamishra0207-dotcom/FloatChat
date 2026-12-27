from streamlit.testing.v1 import AppTest
from pathlib import Path
import json,html,plotly.io as pio

import re,sqlite3
data=json.loads(Path('reports/ten_reviewed.json').read_text(encoding='utf8'))
assert len(data)==10
a=AppTest.from_file('../app.py',default_timeout=140).run()
a.session_state.messages=data
a.run()
assert not a.error and not a.exception and len(a.chat_message)==20
charts=iter(a.get('plotly_chart'))
def render(text):
    s=html.escape(text)
    s=re.sub(r'\[([^\]]+)\]\((https://[^)]+)\)',r'<a href="\2">\1</a>',s)
    s=re.sub(r'\*\*(.+?)\*\*',r'<strong>\1</strong>',s)
    s=re.sub(r'^_(.*?)_$',r'<em>\1</em>',s,flags=re.M)
    return '<p>'+s.replace('\n\n','</p><p>').replace('\n','<br>')+'</p>'
parts=['''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>FloatChat · Ten turns</title><style>body{font:17px/1.55 system-ui;color:#14354b;max-width:800px;padding:4vw;margin:auto}h1{letter-spacing:-1px}h2{font-size:17px;padding:16px;background:#e6f5f2;border-radius:14px;margin-top:40px}a{color:#006968}small,em,details{color:#476475}details{padding:10px}summary{cursor:pointer}p{overflow-wrap:anywhere}</style><h1>FloatChat · Ten turns</h1><small>One conversation · Adjusted Argo · Local checks enabled · Saved responses with interactive charts</small>''']
db=sqlite3.connect('knowledge_index/search.db')
first=True
for n,d in enumerate(data,1):
 r=d['response']
 parts.append(f"<h2>{n}. {html.escape(d['question'])}</h2>"+render(r['answer']))
 if n in (3,4,7,8):
    fig=pio.from_json(next(charts).proto.spec)
    parts.append(pio.to_html(fig,full_html=False,include_plotlyjs=first,config={'responsive':True}))
    first=False
 for i,h in enumerate(r['sources'],1):
    norm=lambda x:re.sub(r'\W+','',x.lower())
    passages=[norm(x[0]) for x in db.execute('select body from docs where source=? and page is ? and url=?',(h['source'],h['page'],h['url']))]
    assert h['evidence'] and all(any(norm(q) in text for text in passages) for q in h['evidence'])
    parts.append(f"<details><summary>[{i}] {html.escape(h['source'])}</summary><a href=\"{html.escape(h['url'])}\">Original source</a><p>"+'</p><p>'.join(map(html.escape,h['evidence']))+'</p></details>')
assert next(charts,None) is None
Path('reports/Ten_turns.html').write_text('\n'.join(parts+['</html>']),encoding='utf8')
print('Rendered 10 responses, 4 charts')

