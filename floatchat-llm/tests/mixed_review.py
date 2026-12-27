"""Mixed review using the same conversation and rate limiter as the app."""
from science_ten import FloatChat, Conversation, qc_policy, Path, json, sys
questions="""Why is surface salinity generally lower in the Bay of Bengal than in the Arabian Sea?
How does that freshwater affect vertical mixing?
Why does the Arabian Sea have an oxygen minimum zone? Explain microbial respiration and ocean circulation.
What is the difference between a thermocline and a halocline?
Why can chlorophyll fluorescence underestimate phytoplankton chlorophyll at midday?
How do Argo floats change their buoyancy to dive and resurface?
Why should we check adjusted Argo data and quality flags before calculating a trend?
What is ocean acidification and does it mean seawater is already acidic?
Compare mean oxygen in both seas at 200 metres.
Can that difference alone prove that respiration is faster in the Bay of Bengal?
Compare temperatures in both seas at 25 metres and explain how wind can affect surface cooling.""".splitlines()
if __name__=='__main__':
    qc_policy.adjusted.set(True)
    bot=FloatChat(Conversation())
    folder=Path('reports/mixed_review')
    folder.mkdir(exist_ok=True)
    try:
        for i,q in enumerate(questions,1):
            path=folder/f'{i:02}.json'
            if len(sys.argv)>1 and str(i) not in sys.argv:
                if path.exists():
                    d=json.loads(path.read_text(encoding='utf8'))
                    bot.conversation.previous=d['context'];bot.last_response=d['response']
                continue
            r=bot.ask(q)
            path.write_text(json.dumps(dict(question=q,response=r,context=bot.conversation.previous),ensure_ascii=False),encoding='utf8')
            print(i,r['calls'],r['answer'],flush=True)
    finally:bot.client.close()
