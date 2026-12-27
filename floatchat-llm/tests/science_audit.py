"""Check recorded evidence identity and render readable transcripts, offline."""
import json,hashlib,re
from collections import Counter
from pathlib import Path
from analytics import NAMES
from synthesis_v11 import publication
out=Path("reports")
kb=Path("knowledge_base")
db=json.loads((kb/'regional_mechanisms.json').read_text(encoding='utf8'))
docs=json.loads((kb/'v10/passages.json').read_text(encoding='utf8'))
def rows(name):
    return [json.loads(line) for line in (out/'logs'/f'{name}.jsonl').read_text(encoding='utf8').splitlines()]

records=rows("science_publish")
assert len(records)==208
flags=Counter()
matched=0
reports=["# Regional science answers",
         "Recorded in the adjusted workflow with Gemini disabled. The first four turns for each parameter form a conversation. The other four formulations start separate chats. Citation numbers restart for each answer. Reference notes are paraphrases. See the JSONL for the evidence associated with each marker."]
for i,(field,title) in enumerate(NAMES.items()):
    sequence=records[i*8:i*8+8]
    reports.append('## '+title)
    for j,t in enumerate(sequence):
        assert field==t['field'] and not t['calls'] and not t['result']
        text=t['answer']
        body=text.split('**Scientific references**')[0]
        markers={int(n) for n in re.findall(r'\[(\d+)\]',body)}
        assert markers==set(range(1,len(t['refs'])+1)) and len(markers)>=2
        assert len({publication(x['url']) for x in t['refs']})>=2
        quoted=False
        for n,h in enumerate(t['refs'],1):
            src,full,plain=db['facts'][h['mechanism']]
            assert publication(db['sources'][src][1])==publication(h['url'])
            assert (h.get('doi') or h['url']) in text
            assert (plain if j==2 else full)+f' [{n}]' in body
            assert hashlib.sha256(h['text'].encode()).hexdigest()==h['passage_hash']
            assert h['spans'] and all(x['quote'] in h['text'] for x in h['spans'])
            for span in h['spans']:
                flags[span['kind']]+=1
                if span['kind']=='indexed passage':
                    assert any(all(x.get(k)==h[k] for k in ('source','text','sha256','url','ordinal')) for x in docs)
                    quoted=True
                else:assert span['kind']=='summary'
        matched+=quoted
        if j==2:assert len(body)<len(sequence[1]['answer'].split('**Scientific references**')[0])
        if j==3:assert text!=sequence[0]['answer']
        if j==4:reports.append("### Alternative formulations in fresh chats")
        reports.extend(['**User**  '+t['q'],text,'---'])
(out/'SCIENCE_COMPARISON_ANSWERS.md').write_text('\n\n'.join(reports),encoding='utf8')
print('Turns',len(records),'with original excerpt',matched,'reference-note only',len(records)-matched,'spans',flags)
chats=rows('science_chat')
if len(chats)==27:
    assert all(not r['calls'] for r in chats)
    body=['# Streamlit follow-ups','Four conversations from the final UI test. Graph requests reuse computed data. The transcript contains the displayed text.']
    for i,r in enumerate(chats):
        if i in [0,12,17,23]:body.append('## Conversation '+str([0,12,17,23].index(i)+1))
        body.extend(['**User**  '+r['q'],r['answer'],'---'])
    (out/'SCIENCE_COMPARISON_FOLLOWUPS.md').write_text('\n\n'.join(body),encoding='utf8')
    print('UI turns',len(chats))

