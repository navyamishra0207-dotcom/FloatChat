"""First-pass questions separate from development templates. Freeze first result."""
import json
from pathlib import Path
import qc_policy
from llm_engine import FloatChat
from conversation_engine import Conversation
prompts=[
 ('Which processes control the oxygen minimum zone in the Arabian Sea?', 'oxygen'),
 ('What causes algal blooms to lower coastal oxygen levels?', 'oxygen'),
 ('Why does wind-driven upwelling bring nutrients toward the surface?', 'nutrient'),
 ('How does warming affect oxygen solubility at saturation?', 'oxygen'),
 ('How can heavy rainfall change vertical mixing in the Bay of Bengal?', 'mix'),
 ('Explain the role of carbon dioxide in ocean acidification.', 'ph'),
 ('What does delayed mode mean for Argo measurements?', 'argo'),
 ('Why might chlorophyll fluorescence fall near midday?', 'fluorescence'),
 ('How is average wind speed different from the magnitude of the average vector?', 'wind'),
 ('Describe the link between monsoon winds and upper ocean heat budgets.', 'wind'),
 ('Compare dissolved oxygen in both seas at 145 dbar in 2021','doxy'),
 ('What is the median temperature at 87.5 m in the Bay of Bengal in 2016?','temperature'),
 ('Average salinty in Arabian Sea at 930 meteres in 2015','salinity'),
 ('Show annual mean nitrate in Arabian Sea at 120 m from 2021 to 2025','nitrate'),
 ('Monthly rainfall in Bay of Bengal in 2009','rain'),
 ('Compare oxygen saturation in both seas at 75 metres','oxygen_sat'),
 ('Minimum daily SST in the Arabian Sea in 2020','oisst'),
 ('Mean northward wind component in Bay of Bengal in 2011','wind_v'),
 ('What are the depths in Bay of Bengal where the temperature is between 12 and 16 degrees?','temperature'),
 ('Mean potential density anomaly in the Arabian Sea at 55 dbar','sigma0')]
def run():
    target=Path('reports/V7_HOLDOUT.json')
    if target.exists():target=target.with_suffix('.repeat.json')
    b=FloatChat();b.offline=True
    qc_policy.adjusted.set(True)
    cases=[]
    for i,(q,expect) in enumerate(prompts):
        b.conversation=Conversation();b.last_response=None
        r=b.ask(q)
        ok=bool(r['sources']) and expect in r['answer'].lower() if i<10 else any(expect in item['plan']['variables'] for item in r['result'])
        cases.append(dict(q=q,text=r['answer'],expected=expect,passed=ok))
        print(i+1,ok,flush=True)
    target.write_text(json.dumps(cases,indent=2,ensure_ascii=False),encoding='utf8')
if __name__=='__main__':run()

