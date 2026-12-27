from streamlit.testing.v1 import AppTest
a=AppTest.from_file('../app.py',default_timeout=200).run()
assert a.selectbox[0].value=='Adjusted Argo'
for q in ['at what dpeth is temperature 15 degree','what is the yearly temperature at dbar 100','Which year was warmest for each?','Which basin was saltier in the top 30 m during July 2023?','And in January?','Do nitrate and oxygen move together in the Arabian Sea?','What was the median chlorophyll in the Bay in June 2025?', 'Explain why surface salinity is low in the Bay of Bengal.']:
    a.chat_input[0].set_value(q).run()
    assert not a.exception and not a.error
    e=a.session_state.messages[-1]['response']
    print(q,e['query'],e['answer'][:350],flush=True)
