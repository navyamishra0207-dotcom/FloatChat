from assistant_engine import plan_question
from llm_engine import FloatChat
bot=FloatChat()
history=[dict(question='Yearly temperature at 100 dbar',plan=dict(tasks=[dict(variables=['temperature'],pressure=100,tolerance=5,group_by=['year','region'])]))]
for q in ['Which year was warmest for each?', 'Show the same thing at 250 metres instead', 'Does salinity track oxygen in the Bay of Bengal?', 'And only during 2021?', 'What are the wind speeds in 2024?']:
    p=plan_question(bot,q,history)
    print(q,p.model_dump(exclude_defaults=True),flush=True)
