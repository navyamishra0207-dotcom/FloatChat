"""Record real app responses. Optional turn numbers replace only those turns."""
from science_ten import FloatChat,Conversation,qc_policy,json,Path,sys
questions="""Could you walk me through coastal upweling and why it can cool the coast?
Why can that also help phytoplanktn thrive?
And how might that help fish?
Wht causes a dead zone after an algal bloom?
Why can't fish just stay there?
Explain ocean acidificaton in simple terms.
How does it affect carbonate and oysters?
Why might a warm surface layer resist vertical mixng?
How can an investigator use Argo quality flags to avoid misleading results?
Compare median salinty at 137 metres in both seas in 2021.
What about in 2023?
Compare dissolved oxygen at 425 dbar in both seas in 2024.
Can this prove microbial respiration was faster in one basin?""".splitlines()
if __name__=='__main__':
    qc_policy.adjusted.set(True)
    folder=Path('reports/priority')
    folder.mkdir(exist_ok=True)
    bot=FloatChat(Conversation())
    try:
        for i,q in enumerate(questions,1):
            path=folder/f'{i:02}.json'
            if len(sys.argv)>1 and str(i) not in sys.argv:
                if path.exists():
                    d=json.loads(path.read_text(encoding='utf8'))
                    bot.conversation.previous=d['context'];bot.last_response=d['response']
                continue
            bot.offline=bot.client is None
            r=bot.ask(q)
            path.write_text(json.dumps(dict(question=q,response=r,context=bot.conversation.previous),ensure_ascii=False),encoding='utf8')
            print(i,r['calls'],r['answer'],flush=True)
    finally:
        if bot.client is not None:bot.client.close()
