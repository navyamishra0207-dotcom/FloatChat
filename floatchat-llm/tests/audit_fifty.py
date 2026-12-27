"""50 new regression scenarios. A leading number links a follow-up to its parent."""
import json,sys,time,traceback,shutil
from pathlib import Path
from llm_engine import FloatChat
from conversation_engine import Conversation
import qc_policy as qc
D=Path('reports/audit50')
questions="""What was the average temperature at 40 m in the Bay of Bengal in March 2021?
1|And in September?
2|Change the depth to 140 metres.
3|What about the Arabian Sea?
4|Use the median instead.
Compare the mean salinity at 75 dbar in both seas during 2024.
6|Give me a graph of these results.
7|Repeat at 275 dbar.
8|Now use 275 metres instead.
9|Show just the Bay of Bengal.
Find the average oxygen concentration in the Arabian Sea at 300 metres in 2022.
11|What was the standard deviation?
12|How many readings was that based on?
Which two years had the lowest median salinity at 45 m in the Bay of Bengal?
14|Now the highest two.
Mean temperature in the Arabian Sea between 20 and 60 m in January 2024.
How many measurements in the Bay of Bengal were colder than 10 °C in 2023?
Where was the lowest salinity in the Arabian Sea during August 2021?
What is the median depth of 20 ± 0.25 °C water in the Arabian Sea in 2022?
What is the median pressure for temperatures around 16 °C within 0.15 °C in the Bay of Bengal in 2024?
For the Arabian Sea, plot monthly mean temperatures at 90 metres for 2020.
Compare mean temperature and salinity for each region at 55 dbar in 2024.
Which basin had the higher 90th percentile temperature in 2022 at 30 m?
Calculate the interquartile range of nitrate in the Bay of Bengal in 2025.
Median pH in the Arabian Sea in 2023 at 100 dbar
How many months have chlorophyll observations in the Bay of Bengal in 2024?
How are temperature and salinity correlated at 70 m in the Arabian Sea in 2021?
What is the average oxygen saturation at 180 metres in the Bay of Bengal in 2025?
Show annual mean NOAA sea surface temperature for each sea.
Median thermocline depth in the Arabian Sea in 2020
Mean mixed layer depth in the Bay of Bengal during 2022
Mean upper 100 m heat content in the Arabian Sea in 2019
Estimate the linear trend of annual mean temperature in the Bay of Bengal at 85 m from 2019 to 2025.
How much did annual mean dissolved oxygen change in percent at 150 dbar in the Arabian Sea between 2019 and 2025?
Compare nitrate and pH in the Bay of Bengal in 2021.
What was the median backscatter at 700 nm in the Arabian Sea in 2024?
What is the average temperature in the Arabian Sea at exactly 100 dbar in 2021?
What was the mean temperature at 0 metres in the Bay of Bengal in 2023?
How much oxygen was measured at 2500 metres in the Bay of Bengal?
What is the average salinity for February 30, 2023?
Which float measured chlorophyll on the Moon?
What is the mean temperature at 75 in the Arabian Sea?
Why is the oxygen minimum zone so persistent in the Arabian Sea? Explain respiration and ventilation with evidence.
How does freshwater from rivers affect vertical mixing in the Bay of Bengal?
Why do BGC Argo sensors need oxygen drift corrections?
What is the difference between raw and delayed-mode Argo profiles?
How can non-photochemical quenching bias estimates of chlorophyll near the ocean surface?
Why can an ocean be rich in nutrients but poor in dissolved oxygen at depth?
How does a thermocline separate surface and subsurface water?
Why do Argo floats use satellites and how do they control buoyancy?""".splitlines()
assert len(questions)==50
def main():
    D.mkdir(exist_ok=True);qc.adjusted.set(True)
    ids=list(map(int,sys.argv[1:])) or range(1,len(questions)+1)
    bot=FloatChat()
    for n in ids:
        prefix,_,q=questions[n-1].rpartition('|')
        path=D/f'{n:02}.json'
        if path.exists() and not (D/f'original{n:02}.json').exists():shutil.copyfile(path,D/f'original{n:02}.json')
        prev=json.loads((D/f'{int(prefix):02}.json').read_text(encoding='utf8')) if prefix else {}
        bot.conversation=Conversation(prev.get('context'));bot.last_response=prev.get('response')
        start=bot.calls
        try:
            r=bot.ask(q)
            data=dict(q=q,context=bot.conversation.previous,response=r,calls=bot.calls-start)
            path.write_text(json.dumps(data,allow_nan=False,ensure_ascii=False),encoding='utf8')
            print(n,data['calls'],r['answer'][:52],flush=True)
        except Exception as e:
            print(n,type(e).__name__,getattr(e,'code',None),traceback.extract_tb(e.__traceback__)[-1].lineno,flush=True)
            if getattr(e,'code',None)==429:break
    bot.client.close()
if __name__=='__main__':main()
