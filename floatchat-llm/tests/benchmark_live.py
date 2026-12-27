"""Optional Gemini planning benchmark with frozen local regression values."""
import json, math
from pathlib import Path
from llm_engine import FloatChat
CASES=[
    ('What was the mean temperature at 500 dbar in the Arabian Sea in 2022?',1490,12.619433285886009),
    ('Average dissolved oxygen at 100 dbar in the Arabian Sea in 2022?',673,80.39664017286202),
    ('Summarize screened salinity at 100 dbar in the Arabian Sea in 2022.',1978,35.90838112459868),
    ('Summarize unscreened salinity at 100 dbar in the Arabian Sea in 2022.',2187,34.20482756157253),
    ('How many dissolved oxygen observations were below 20 micromoles/kg during 2022?',27070,None),
    ('At what depths was temperature 0 degrees Celsius within 0.1 degrees using screened data?',0,None),
]
if __name__=='__main__':
    bot=FloatChat()
    report=[]
    for question,count,mean in CASES:
        bot.conversation.reset()
        response=bot.ask(question)
        r=response['result']
        ok=r.get('count')==count and (mean is None or (r.get('mean') is not None and math.isclose(r['mean'],mean,abs_tol=1e-8)))
        print(ok,question,response['query'],flush=True)
        report.append(dict(question=question,passed=ok,plan=response['query'],expected_count=count,actual_count=r.get('count'),expected_mean=mean,actual_mean=r.get('mean')))
    Path('reports/numerical_results.json').write_text(json.dumps(report,indent=2))
    assert all(x['passed'] for x in report)
