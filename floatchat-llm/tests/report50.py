from verify50 import D,test,json,Path,re
questions=Path('tests/audit_fifty.py').read_text(encoding='utf-8-sig').split('"""')[3].splitlines()
lines=['# FloatChat | 50-question audit','38 data and graph cases · 4 boundary cases · 8 scientific explanations',
'The app ran each question with the indicated conversation history. Affected cases were rerun after fixes. These are the retained responses, including local calculations and Gemini answers.',
'Numerical checks compare selected fields against separate calculations on the same data snapshot. Citation checks match the cited evidence to indexed passages. They cannot guarantee every interpretation. Charts were rendered separately in Streamlit. Missing observations do not imply zero concentration.']
for n,q in enumerate(questions,1):
    item=json.loads((D/f'{n:02}.json').read_text(encoding='utf8'))
    test(n,item)
    r=item['response']
    parent,_,question=q.rpartition('|')
    assert item['q']==question
    lines.extend([f'## {n}. {question}',(f'Follow-up to {parent} · ' if parent else '')+str(item['calls'])+' Gemini calls',r['answer']])
    if n==7:lines.append('Graph replay using the comparison in question 6.')
    for i in sorted(set(map(int,re.findall(r'\[(\d+)\]',r['answer'])))):
        h=r['sources'][i-1]
        lines.append(f"Source {i} · [{h['source']}]({h['url']}) · page {h['page']}")
    lines.append(f'[Saved response and supporting data](audit50/{n:02}.json)')
Path('reports/AUDIT_50.md').write_text('\n\n'.join(lines),encoding='utf8')
