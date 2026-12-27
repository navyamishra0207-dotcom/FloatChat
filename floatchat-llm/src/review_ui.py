"""Opt-in reviewed mappings for one local desktop installation."""
import streamlit as st
import json
import memory_store as memory
from analytics import Plan
from pydantic import ValidationError

def settings():
    on=st.checkbox('Use saved corrections',help='Local desktop only. All users of this installation share saved questions and corrections.')
    memory.enabled.set(on)
    if on:
        with st.popover('Saved corrections'):
            st.caption('Only explicitly approved calculations are reused. Values are always computed from the selected data.')
            for j,(q,note,saved) in enumerate(memory.entries()):
                st.text(q)
                st.caption(('Approved · ' if saved else 'Review · ')+note)
                if st.button('Forget',key=f'drop_{j}'):
                    memory.forget(q)
                    st.session_state.response_cache={}
                    st.rerun()
    with st.popover('Answer settings'):
        st.number_input('Surface layer thickness (m)',min_value=1,max_value=50,value=10,key='surface_window')
        st.checkbox('Keep answers brief',key='brief',value=True)
        st.caption('Explicit depth intervals override the surface default.')
        if st.button('Clear session cache'):
            st.session_state.response_cache={}
            st.success('Cleared saved responses in this session.')

def review(entry,i):
    if not memory.enabled.get():return
    with st.popover('Review answer',icon=':material/rate_review:'):
        q=entry['question']
        if st.button('Find similar approved questions',key=f'near{i}'):
            st.text(memory.suggestion(q) or 'No similar approved question.')
        note=st.text_input('What should change?',key=f'note{i}')
        if st.button('Save feedback only',key=f'nosave{i}'):
            memory.save(q,None,note)
            st.session_state.response_cache={}
            st.success('Recorded locally. No plan will be reused.')
        r=entry['response']
        if not r['result']:return
        st.caption('Approve only standalone questions. Edit the filters if needed. Saving applies this calculation to the same wording in a new chat.')
        plan={'tasks':[t['plan'] for t in r['result']]}
        if r['query'].get('science'):plan['science']=r['query']['science']
        raw=st.text_area('Calculation to remember',json.dumps(plan,indent=2),height=175,key=f'review{i}')
        if st.button('Approve calculation',key=f'approve{i}'):
            try:
                plan=Plan.model_validate_json(raw)
                memory.save(q,plan.model_dump(),note)
                st.session_state.response_cache={}
                st.success('Approved. Start a new chat to use the saved plan.')
            except ValueError:st.warning('Invalid calculation. Check variable names, dates, units and filters.')
