"""Offline cross-parameter comparison checks, with actual assistant and Plotly paths."""
import os
os.environ["GEMINI_API_KEY"]=""
from types import SimpleNamespace
from analytics import NAMES,DIAGNOSTICS,SURFACE,region_name
from dialogue_v11 import route
from assistant_engine import answer,fmt
from conversation_engine import Conversation
from adjusted_ui import regional_chart
import qc_policy,sys,json,pandas as pd
from pathlib import Path

def examples(n):
    return [f"Arabian Sea {n} vs Bay of Bengal {n}",
            f"{n} in BoB versus {n} in the Arabian Sea",
            f"Contrast {n} across both basins",
            f"Can you compare the {n} of the Arabian Sea and Bay of Bengal?",
            f"Arabian Sea vs. Bay of Bengal: {n}",
            f"How does {n} in the Bay of Bengal compare with the Arabian Sea?",
            f"Plot the average {n} for both regions",
            f"What's the difference in {n} between the two seas?",
            f"Which sea has higher {n}, Arabian Sea or BoB?",
            f"Compare {n} between the Arabian Sea and Bay of Bengal"]

def check_chart(o,stat):
    frame=pd.DataFrame(o['rows'])
    frame['region']=frame.region.map(region_name)
    expected=dict(zip(frame.region,frame[stat]))
    assert len(expected)==2 and frame['count'].min()>0
    fig=regional_chart(frame,stat,NAMES[o['variable']])
    assert {x:y for tr in fig.data for x,y in zip(tr.x,tr.y)}==expected

def run(label):
    qc_policy.adjusted.set(True)
    errors=[]
    count=0
    with Path('reports/logs/'+label+'.jsonl').open('w',encoding='utf8') as stream:
        for i,(v,n) in enumerate(NAMES.items()):
            bot=SimpleNamespace(offline=True,calls=0,conversation=Conversation())
            queries=[examples(n)[i%10],"Give me a bar graph for that","Now restrict it to 2022","Use the median instead","Plot both side by side"]
            if v not in SURFACE|DIAGNOSTICS:queries+=["Same comparison at 100 metres","Now at 250 dbar"]
            for j,q in enumerate(queries):
                try:
                    r=answer(bot,q)
                    assert not r['calls'] and len(r['result'])==1,'no single result'
                    item=r['result'][0]
                    t=item['plan']
                    stat='median' if j>=3 else 'mean'
                    assert t['variables']==[v] and t['group_by']==['region'] and t['statistic']==stat,'wrong task'
                    assert (t.get('start'),t.get('end'))==(('2022-01-01','2022-12-31') if j>=2 else (None,None)),'wrong year'
                    assert t.get('depth')==(100 if j==5 else None) and t.get('pressure')==(250 if j==6 else None),'wrong level'
                    o=item['outputs'][0]
                    assert o['variable']==v
                    if j in (1,4):
                        assert r.get('graph_only') and o['result_id']==last,'graph changed result'
                        eligible=[row for row in o['rows'] if row['count']]
                        if len(eligible)==2:
                            check_chart(o,stat)
                        elif not eligible:
                            assert "no matching observations" in r["answer"].lower()
                        else:
                            assert "only one sea" in r["answer"].lower()
                    elif len(o['rows'])==2 and all(x['count'] for x in o['rows']):
                        assert all(fmt(x[stat]) in r['answer'] for x in o['rows']),'values missing'
                    assert 'https://' in r['answer'], 'missing data citation'
                    last=o['result_id']
                    print(json.dumps(dict(v=v,q=q,text=r['answer'],task=t,id=last,rows=o['rows']),default=str),file=stream,flush=True)
                    count+=1
                except Exception as exc:
                    errors.append((v,j,type(exc).__name__,str(exc)[:65] if isinstance(exc,AssertionError) else ''))
                    break
            print(v,count,errors[-1:] if errors and errors[-1][0]==v else 'OK',flush=True)
    print('Completed',count,'Failures',errors)
    assert not errors

if __name__=='__main__':run(sys.argv[1])

