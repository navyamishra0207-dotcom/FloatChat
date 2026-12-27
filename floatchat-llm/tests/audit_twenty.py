"""Live assessment. Each new thread has independent history. Uses configured Gemini quota."""
from pathlib import Path
import json,sys,time
import qc_policy
from llm_engine import FloatChat
from conversation_engine import Conversation
ROOT=Path('reports/audit20')
cases=[
(0,'How many floats and months of adjusted pH coverage are there per sea across 2019 to 2025?'),
(1,'For the Bay only, what was the median pH between 50 and 150 metres in 2025?'),
(2,'Repeat that for 2022. Is there enough data to compare?'),
(0,'Compare median nitrate in the Arabian Sea at 50 and 500 dbar in 2024.'),
(0,'How strongly were nitrate and dissolved oxygen correlated in the Bay of Bengal below 200 metres in 2025?'),
(5,'What if we restrict that to the upper 100 metres instead?'),
(0,'Which three calendar months had the highest mean chlorophyll-a in the upper 40 m of the Arabian Sea, pooling 2019 through 2025?'),
(7,'Give me the bottom two instead, using medians.'),
(0,'Compare the 75th percentile of particle backscatter at 700 nm between the two basins, 10 to 100 m deep, in 2023.'),
(0,'In the Arabian Sea in 2021, how does chlorophyll correlate with particle backscatter at 700 nm within the top 75 m?'),
(0,'Where and when was the largest dissolved oxygen reading in the Bay between 300 and 600 dbar during 2021?'),
(0,'How many salinity readings exceeded 36 PSU while the temperature was above 25 C in the Arabian Sea in April 2022?'),
(0,'What is the typical depth of water at 18 plus or minus 0.2 degrees Celsius in the Bay of Bengal in 2020?'),
(0,'Compare mean temperature by season in the Arabian Sea at 150 dbar during 2023.'),
(14,'Now switch to 150 metres in the other sea and give standard deviations instead.'),
(0,'Compare mean surface salinity in the top 10 m in both seas in August 2022 and explain why freshwater can stratify the Bay of Bengal. Cite the science.'),
(0,'Why does respiration affect oxygen in the Arabian Sea oxygen minimum zone, and what role does ventilation play? Cite sources.'),
(0,'Why can daytime fluorescence underestimate chlorophyll in surface waters on BGC Argo floats? Give evidence.'),
(0,'How do adjusted Argo data and their QC flags differ from unadjusted readings? Cite Argo guidance.'),
(0,'Can you estimate the change in Bay of Bengal pH from 2019 to 2025 using those two years alone? Show the coverage for both endpoint years.')]
def main():
    sys.stdout.reconfigure(encoding='utf8')
    ROOT.mkdir(exist_ok=True)
    qc_policy.adjusted.set(True)
    for n in (list(map(int,sys.argv[1:])) or range(1,21)):
        parent,q=cases[n-1]
        path=ROOT/f'{n:02}.json'
        prev=json.loads((ROOT/f'{parent:02}.json').read_text(encoding='utf8'))['context'] if parent else None
        bot=FloatChat(Conversation(prev))
        try:
            r=bot.ask(q)
            path.write_text(json.dumps(dict(question=q,context=bot.conversation.previous,response=r),ensure_ascii=False,indent=2),encoding='utf8')
            print(n,r['answer'][:90],flush=True)
        except Exception as e:
            print(n,type(e).__name__,getattr(e,'code',None),flush=True)
            if getattr(e,'code',None)==429:break
        finally:bot.client.close()
if __name__=='__main__':main()
