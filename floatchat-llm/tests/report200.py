"""Create a portable, searchable, self-contained benchmark report."""
import json,html,re
from pathlib import Path
from check200 import check,D
esc=html.escape
cards=[];kinds={};calls=0;offline=0
for i in range(1,201):
    saved=json.loads((D/f'{i:03}.json').read_text(encoding='utf8'))
    final=json.loads((D/f'final_{i:03}.json').read_text(encoding='utf8'))
    check(i,{**saved,'response':final})
    c=saved['case'];kind=c['kind'];kinds[kind]=kinds.get(kind,0)+1
    calls+=saved['calls'];offline+=int(not saved['calls'])
    q=esc(c['q'])
    answer=esc(final['answer'])
    answer=re.sub(r'\*\*(.*?)\*\*',r'<strong>\1</strong>',answer)
    answer=re.sub(r'\[([^\]]+)\]\((https://[^)]+)\)',r'<a href="\2">\1</a>',answer)
    answer=re.sub(r'(?m)^_(.*)_$',r'<small>\1</small>',answer)
    def source(m):
        h=final['sources'][int(m[1])-1]
        page=h.get('page')
        url=h['url']+(f'#page={page}' if page else '')
        return f'<a href="{esc(url)}">[{m[1]}'+(f', p. {page}' if page else ', summary' if h['source'].endswith('-summary.txt') else '')+']</a>'
    answer=re.sub(r'\[(\d+)\]',source,answer)
    parent=f" · follows {c['parent']}" if c.get('parent') else ''
    status='Source passage matched' if i<=25 else 'Clarified or declined' if 161<=i<=190 else 'Calculation checked'
    cards.append(f"""<article data-kind="{kind}"><small>{i:03} · {kind.upper()}{parent} · {saved['calls']} API calls</small>
    <h2>{q}</h2><div class="answer">{answer}</div><footer>{status}</footer></article>""")
head="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>FloatChat | 200-question audit</title>
<style>body{background:#f0f7f8;color:#143653;font:16px/1.5 system-ui;margin:auto;max-width:940px;padding:5%}h1{font-size:clamp(2rem,6vw,4rem);line-height:1.1;margin:15px 0}h2{font-size:1.15rem}small,footer{color:#13695f;font-size:.85rem}article,header{background:white;padding:24px;border-radius:18px;margin:16px 0;border:1px solid #dbe9ef}header{background:#09334a;color:white}a{color:#036a83}nav{display:flex;gap:12px;position:sticky;top:0;background:#f0f7f8;padding:12px 0;flex-wrap:wrap}input,select{border-radius:10px;border:1px solid #83aebe;padding:12px;font-size:16px}input{flex:1;min-width:140px}.answer{white-space:pre-line}footer{padding-top:12px;margin-top:16px;border-top:1px solid #e4edee}output{padding:12px}@media print{nav{display:none}article{break-inside:avoid}}</style>
<header>FLOATCHAT &nbsp; / &nbsp; REGIONAL OCEAN DATA<h1>200 questions tested</h1>
<p>145 calculation or coverage checks · 25 citation checks · 30 ambiguous or unavailable requests</p></header>
<p>Each question ran through FloatChat. Selected failures were corrected and retested. The report shows final replay answers using the saved Gemini plans and research responses. Local computation ran again. Only ten prompts were reserved for the final challenge. Many others use variations of shared question patterns, so this is a regression benchmark, not an estimate of accuracy on arbitrary questions.</p>
<p>Calculations were checked against pandas on the same prepared observations. Profile diagnostics also received 15 independent profile spot checks. Scientific citations were matched to indexed passages and reviewed for relevance. Some links point to the originals behind local paraphrases. Matching a passage does not prove that every claim or explanation is complete.</p>
"""
head+=f'<p>Retained runs used {calls} Gemini requests. {offline} questions used no API calls. The local request log recorded 115 attempts including development reruns, with a peak of 12 per rolling minute. These counts exclude activity outside FloatChat.</p>'
head+='<nav><input id="search" placeholder="Search questions and answers" aria-label="Search"><select id="filter" aria-label="Category"><option value="">All categories</option>'+''.join(f'<option value="{k}">{k} ({v})</option>' for k,v in kinds.items())+'</select><output id="total">200 results</output></nav>'
tail="""<script>const q=document.querySelector('input'),f=document.querySelector('select');function update(){let n=0;for(let a of document.querySelectorAll('article')){a.hidden=!!((f.value&&a.dataset.kind!==f.value)||!a.textContent.toLowerCase().includes(q.value.toLowerCase()));if(!a.hidden)n++}document.querySelector('output').value=n+' results'}q.oninput=f.onchange=update</script></html>"""
Path('reports/FloatChat_200.html').write_text(head+''.join(cards)+tail,encoding='utf8')
print(len(cards),calls,offline)
