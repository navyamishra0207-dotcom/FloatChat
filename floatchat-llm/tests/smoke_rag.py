"""Optional Gemini integration checks. Uses public samples, never sends local results."""
from llm_engine import FloatChat
def smoke():
    bot=FloatChat()
    for question in ['What is Argo and how do its floats work?',
                     'Why does freshwater cause stratification in the Bay of Bengal?',
                     'Compare temperature and salinity in both seas from 100 to 200 metres in 2022 where temperature exceeds 10 degrees C.']:
        r=bot.ask(question)
        print(r['query'],ascii(r['answer'][:480]),flush=True)
        if question.startswith('Compare'):
            assert len(r['result']['rows'])==4 and r['query']['conditions']
        else:
            assert any(h.get('evidence') for h in r['sources'])
if __name__=='__main__':
    smoke()
