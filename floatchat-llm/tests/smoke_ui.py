from streamlit.testing.v1 import AppTest
from llm_engine import Query,execute,format_answer
from rag import retrieve
a=AppTest.from_file('../app.py',default_timeout=60).run()
assert not a.exception and not a.error
a.text_input[0].set_value('What is Argo?').run()
assert len(a.sidebar.expander)==5 and not a.exception
q=Query(action='multi_statistics',variables=['temperature','salinity'],regions=['Arabian Sea','Bay of Bengal'],year=2022)
r=execute(q)
a.session_state.messages=[dict(question='Compare',response=dict(query=q.model_dump(exclude_none=True),result=r,answer=format_answer(q,r),sources=[])),dict(question='Argo',response=dict(query=dict(action='knowledge'),result={},answer='Example [1]',sources=retrieve('Argo floats')))]
a.run()
print('errors',list(a.exception),list(a.error),'tables',len(a.dataframe),'sources',len(a.expander))
assert not a.exception and len(a.dataframe)==1
from visualization import create_chart
q=Query(action='compare_regions',variable='salinity',year=2022,pressure=100.)
r=execute(q)
response=dict(query=q.model_dump(exclude_none=True),result=r,answer=format_answer(q,r),sources=[])
fig=create_chart(response)
a.session_state.messages=[dict(question='Compare salinity',response=response,figure=fig.to_json())]
a.run()
assert not a.exception and len(a.get('plotly_chart'))==1 and len(a.get('download_button'))==3
a.sidebar.button[0].click().run()
assert not a.exception and not a.session_state.messages
print('Chart, export controls and new chat passed')
