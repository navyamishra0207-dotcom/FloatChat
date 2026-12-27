import qc_policy as qc
from llm_engine import FloatChat
qc.adjusted.set(True)
bot=FloatChat()
for q in ['at what dpeth is temperature 15 degree','what is the yearly temperature at dbar 100','Just give me the hottest year in each one','Which sea was saltier in the upper 30 metres in July 2023?', 'And in January?', 'Do nitrate and oxygen move together in the Arabian Sea?', 'How much pH data do we have in the Bay in 2019?', 'Why does the Bay of Bengal tend to have fresher surface water?']:
    try:
        r=bot.ask(q)
        print(q,r['query'],r['answer'][:520],flush=True)
    except Exception as e:print(type(e),getattr(e,'code',None),flush=True)
