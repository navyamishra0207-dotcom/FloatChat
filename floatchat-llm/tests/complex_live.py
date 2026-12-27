"""Run selected end-to-end tests in fresh Streamlit sessions. Uses Gemini."""
from pathlib import Path
import json,sys
QUESTIONS=[
'Compare mean salinity between the Arabian Sea and Bay of Bengal in the top 30 metres in 2021 and explain how rainfall, rivers and evaporation influence this contrast.',
'Calculate mean dissolved oxygen in the Arabian Sea between 300 and 700 metres in 2022 for readings below 20 micromoles/kg and explain why oxygen minimum zones form.',
'Show monthly average salinity in the Bay of Bengal at 10 dbar plus or minus 3 dbar in 2022 and explain how monsoon runoff affects near-surface salinity.',
'Compare average temperature and salinity across both seas at 500 dbar plus or minus 10 dbar in 2020 and explain how water mass transport affects subsurface salinity.',
'Show yearly mean temperature in the Arabian Sea between 50 and 100 metres from January 1, 2020 through December 31, 2024 and explain how monsoon winds affect mixing there.',
'Calculate the average salinity in the Bay of Bengal from June 1 through September 30, 2021 at depths from 0 to 50 metres where temperature exceeded 28 degrees Celsius and explain how freshwater stratification affects mixing.',
'Show the maximum screened temperature in the Bay of Bengal above 50 metres depth (0 to 50 m) in 2023 and explain how solar heating and wind affect the surface layer.',
'Compare mean dissolved oxygen between both seas at 200 dbar in 2021 and explain how ventilation affects oxygen in these regions.',
'Show the median depth and depth range where Arabian Sea temperature was 15 degrees Celsius within 0.2 degrees in 2022 and explain what a thermocline is.',
'Calculate average temperature and salinity in the Bay of Bengal between 20 and 80 metres in October 2022 and explain how a barrier layer affects ocean heat storage.'
]
OUT=Path('reports/complex_audit')
if __name__=='__main__':
    from streamlit.testing.v1 import AppTest
    OUT.mkdir(exist_ok=True)
    for n in list(map(int,sys.argv[1:])) or range(1,11):
        q=QUESTIONS[n-1]
        app=AppTest.from_file('../app.py',default_timeout=180).run()
        app.chat_input[0].set_value(q).run()
        e=app.session_state.messages[-1]
        r=e.get('response',{})
        record=dict(question=q,response=r,chart=bool(app.get('plotly_chart')),errors=[str(x) for x in [e.get('error'),e.get('chart_error'),*app.exception] if x])
        (OUT/f'{n}.json').write_text(json.dumps(record,ensure_ascii=False,indent=2,default=str),encoding='utf8')
        print(n,r.get('query',{}).get('action'),sum(len(h.get('evidence',[])) for h in r.get('sources',[])),len(record['errors']),flush=True)
