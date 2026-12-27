"""One science conversation with live Gemini and retained source passages."""
import json,sys,time
from pathlib import Path
from conversation_engine import Conversation
from llm_engine import FloatChat
import qc_policy
questions="""What distinguishes a marine heatwave from an ordinary warm spell in the ocean?
Why can the sea surface cool after a tropical cyclone passes?
Where does that heat go?
Why can warm seawater hold less dissolved oxygen than cold seawater?
How can photosynthesis change oxygen levels during daylight?
What happens to those oxygen levels after sunset, and why?
What is a barrier layer in the ocean?
How does it affect heat exchange in the Bay of Bengal?
What extra information do biogeochemical Argo floats collect compared with standard Argo floats?
Why should researchers check the data mode separately for each of those sensors?""".splitlines()
if __name__=='__main__':
    qc_policy.adjusted.set(True)
    bot=FloatChat(Conversation())
    folder=Path('reports')/sys.argv[1]
    folder.mkdir(exist_ok=True)
    try:
        for i,q in enumerate(questions,1):
            if len(sys.argv)>2 and i>max(map(int,sys.argv[2:])):break
            path=folder/f'{i:02}.json'
            if len(sys.argv)>2 and str(i) not in sys.argv[2:]:
                d=json.loads(path.read_text(encoding='utf8'))
                bot.conversation.previous=d['context'];bot.last_response=d['response']
                continue
            start=time.monotonic()
            r=bot.ask(q)
            path.write_text(json.dumps(dict(question=q,response=r,context=bot.conversation.previous),ensure_ascii=False),encoding='utf8')
            print(i,r['calls'],round(time.monotonic()-start),r['answer'][:95],flush=True)
    finally:bot.client.close()
