"""Ten consecutive live turns using the same backend and history as Streamlit."""
from pathlib import Path
import json,sys
from llm_engine import FloatChat
from conversation_engine import Conversation
import qc_policy
questions="""What was the average temperature at 65 m in the Arabian Sea in February 2022?
How about August instead?
Compare both seas at that depth.
Show me a graph of that comparison.
What was the median nitrate concentration between 150 and 250 dbar in the Arabian Sea in 2024?
What about the Bay of Bengal?
At what depths was chlorophyll-a between 0.2 and 0.6 mg/m³ in the Arabian Sea in 2023?
Use pressure instead.
How many months had NOAA SST between 27 and 29 degrees in the Bay of Bengal in 2022?
Why do Argo floats spend most of their time underwater instead of staying at the surface? Cite your sources.""".splitlines()
if __name__=='__main__':
    qc_policy.adjusted.set(True)
    bot=FloatChat(Conversation())
    data=[]
    try:
        for i,q in enumerate(questions,1):
            r=bot.ask(q)
            data.append(dict(question=q,response=r))
            Path('reports/'+sys.argv[1]+'.json').write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
            print(i,r['calls'],r['answer'][:75],flush=True)
    finally:bot.client.close()
