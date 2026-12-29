"""FloatChat — Streamlit frontend for the existing local Argo query engine."""
import json
import os
from pathlib import Path
import pandas as pd
import streamlit as st
import sys
ROOT = Path(__file__).resolve().parent
if str(ROOT / 'src') not in sys.path:
    sys.path.insert(0, str(ROOT / 'src'))
import qc_policy as qc

st.set_page_config(page_title='FloatChat V8 | Ocean intelligence', page_icon='🌊', layout='wide')
from llm_engine import FloatChat
from conversation_engine import Conversation
import argo_connector
from dotenv import load_dotenv
from visualization import create_chart
import plotly.io as pio

load_dotenv(ROOT / ".env")
import base64
art=base64.b64encode((ROOT/'assets'/'ocean.svg').read_bytes()).decode()
styles=(ROOT/'assets'/'design.css').read_text(encoding='utf-8-sig').replace('ART',art)
st.html('<style>'+styles+'</style>')

EXAMPLES = [
 'What is the average dissolved oxygen at 100 dbar in the Arabian Sea in 2022?',
 'Compare salinity between the Arabian Sea and Bay of Bengal at 100 dbar in 2022.',
 'Show monthly temperature trends in the Bay of Bengal at 100 dbar in 2023.',
 'Show the correlation between ocean variables in the Arabian Sea in 2022.',
 'Show temperature float locations in the Arabian Sea in 2022.',
]

def safe_error(exc):
    code=getattr(exc,'code',None)
    if code==429:return 'Gemini reached its request limit. Please try again later.'
    if code in (401,403):return 'Gemini access failed. Check your API key and model permissions.'
    if code in (500,502,503,504):return 'Gemini is temporarily unavailable. Please try again.'
    if isinstance(exc,ValueError) and '4000 characters' in str(exc):return 'Enter a question of up to 4,000 characters.'
    return 'The request failed ('+type(exc).__name__+'). Please try a narrower question or retry.'

def table_for(action,result):
    if action=='compare_regions':
        return pd.DataFrame([{'region':r.replace('_',' ').title(),**{k:v for k,v in s.items() if not isinstance(v,(dict,list))}} for r,s in result.items()])
    if action=='correlation':
        return pd.DataFrame(result['correlation']).rename_axis('variable').reset_index()
    if 'rows' in result: return pd.DataFrame(result['rows'])
    if action in ('statistics','advanced_statistics'): return pd.DataFrame([{k:v for k,v in result.items() if not isinstance(v,(dict,list))}])
    return pd.DataFrame()

def warnings_for(action,result):
    if action=='compare_regions':
        return list(dict.fromkeys(w for s in result.values() for w in s.get('warnings',[])))
    return result.get('warnings',[])

def show_sources(sources):
    for number, hit in enumerate(sources,1):
        page=hit['page']
        label=f"[{number}] {hit['source'].split('/')[-1]}"
        if page:
            label+=f' · PDF page {page}'
        with st.expander(label):
            if hit['url']:
                st.link_button('Open original',hit['url']+(f'#page={page}' if page else ''))
            for quote in hit.get('evidence',[]):
                st.caption('Source summary · paraphrased' if hit['source'].endswith('-summary.txt') else 'Supporting quote')
                st.text(quote)
            st.text(hit['text'])

def show_response(entry,i):
    with st.chat_message('assistant',avatar=':material/waves:'):
        if 'error' in entry:
            st.error(entry['error']); return
        response=entry['response']; q=response['query']; r=response['result']; action=q['action']
        if action=='analysis':
            from adjusted_ui import display
            display(response,i)
            from review_ui import review
            review(entry,i)
            return
        kind='Live Argo' if response.get('screening')=='Live Argo service' else 'Research' if action=='knowledge' else 'Analysis'
        st.html('<div class="label">FloatChat · '+kind+'</div>')
        st.markdown(response['answer'])
        if response.get('sources'):
            st.caption('AI-reviewed citations. Check the supporting quotes against the original paper.')
        show_sources(response.get('sources',[]))
        if action=='knowledge' or 'message' in r: return
        if action in ('statistics','advanced_statistics'):
            cols=st.columns(3)
            cols[0].metric('Mean',f"{r['mean']:.2f} {r['unit']}" if r['mean'] is not None else 'N/A')
            cols[1].metric('Observations',f"{r['count']:,}")
            cols[2].metric('Excluded',f"{r['excluded_count']:,}")
        elif action=='compare_regions':
            cols=st.columns(len(r))
            for col,(region,s) in zip(cols,r.items()):
                col.metric(region.replace('_',' ').title(),f"{s['mean']:.2f} {s['unit']}" if s['mean'] is not None else 'N/A')
                col.caption(f"{s['count']:,} observations")
        if entry.get('figure'):
            fig=pio.from_json(entry['figure'])
            fig.update_layout(paper_bgcolor='#ffffff',plot_bgcolor='#ffffff',font=dict(family='Arial, sans-serif',color='#102e46',size=13),title_font=dict(size=19),hoverlabel=dict(bgcolor='#102e46',font_color='white'))
            st.plotly_chart(fig,width='stretch',key=f'chart_{i}',config={'displaylogo':False,'toImageButtonOptions':{'format':'png','filename':f'floatchat_{action}'}})
            st.download_button('Download interactive chart (HTML)',fig.to_html(full_html=True,include_plotlyjs=True),file_name=f'floatchat_{action}.html',mime='text/html',key=f'html_{i}')
        if entry.get('chart_error'): st.warning('Chart unavailable: '+entry['chart_error'])
        warnings=warnings_for(action,r)
        if warnings:
            badge=response.get('screening','Previous query')
            if badge=='Argo QC 1' and action in ('time_series','advanced_time_series'):
                unknown=sum(x.get('qc_missing',0) for x in r['rows'])
                excluded=sum(x['excluded_count'] for x in r['rows'])
                st.caption(f'{badge} · {excluded-unknown:,} excluded by flag · {unknown:,} missing QC')
            else:
                st.caption(badge)
            if badge=='Argo QC 1' and q.get('variable')=='doxy':
                st.warning('Most raw oxygen observations do not have flag 1. Results reflect limited coverage.')
            with st.expander('Scientific data quality notes',expanded=False):
                for w in dict.fromkeys(warnings): st.write('• '+w)
                review=r.get('spike_review')
                if review:
                    st.write(f"Local review covered {review['checked']:,} readings. {r['count']-review['checked']:,} lacked suitable neighbors.")
                    st.caption('Each adjacent level must be unique, in the same profile and within 25 dbar. This local diagnostic does not alter official flags.')
                    st.link_button('Argo manual · spike test','https://repository.oceanbestpractices.org/server9/api/core/bitstreams/b17d6be0-b6c2-4190-a22e-a7c467f025dd/content#page=11')


        with st.expander('View computed data and export'):
            df=table_for(action,r)
            if action in ('vertical_profile','float_locations'):
                st.caption(f"Table/export contains {r['preview_rows']:,} of {r['total_rows']:,} local records. The chart uses local data, with map sampling when necessary.")
            if action=='inverse_query':
                st.caption(f"Showing {r['preview_rows']:,} of {r['count']:,} readings. The chart and percentiles use every match.")
                if r.get('histogram'):
                    st.download_button('Download distribution (CSV)',pd.DataFrame(r['histogram']).to_csv(index=False),file_name='distribution.csv',mime='text/csv',key=f'bins_{i}')
                if r.get('spike_review',{}).get('examples'):
                    st.dataframe(pd.DataFrame(r['spike_review']['examples']),hide_index=True,width='stretch')
            if action in ('extreme_value','rank_values'):
                st.json({k:v for k,v in r.items() if k not in ('rows','warnings')})
            if not df.empty:
                st.dataframe(df,hide_index=True,width='stretch')
                st.download_button('Download displayed data (CSV)',df.to_csv(index=False).encode('utf-8'),file_name=f'floatchat_{action}.csv',mime='text/csv',key=f'csv_{i}')
            st.download_button('Download computed result (JSON)',json.dumps(response,indent=2,ensure_ascii=False),file_name='floatchat_result.json',mime='application/json',key=f'json_{i}')
        if action!='inverse_query':
            with st.expander('Structured query'):
                st.json(q)

if 'messages' not in st.session_state: st.session_state.messages=[]
if 'previous_plan' not in st.session_state: st.session_state.previous_plan=None
with st.sidebar:
    st.html('<div class="brand"><i>≈</i>FloatChat</div>')
    if st.button('New chat',icon=':material/add:',width='stretch',type='primary'):
        st.session_state.pop('regional_snapshot',None)
        st.session_state.messages=[]; st.session_state.previous_plan=None; st.rerun()
    st.divider()
    available=qc.adjusted_ready()
    use_adjusted=available and st.selectbox('Dataset',['Adjusted Argo','Original snapshot'])=='Adjusted Argo'
    qc.adjusted.set(use_adjusted)
    if not available:st.warning('Adjusted data missing or stale. Using original snapshot. See INSTALL.md.')
    st.caption('Arabian Sea · Bay of Bengal · 2019–2025 default')
    ready=qc.available()
    if use_adjusted:
        qc.local_checks.set(st.toggle('Extra local checks',value=True,help='Screen implausible values and temperature or salinity spikes. Turn off for official flags alone.'))
        qc.official.set(True)
        st.caption('Argo QC 1 · NOAA ERSSTv5')
        from review_ui import settings
        settings()
        from gemini_pacing import recent_count
        st.caption(f'{recent_count()} Gemini calls in the last minute · local cap 12 · provider limit 14')
    else:
        strict=st.toggle('Official Argo QC',value=ready,disabled=not ready,help='Require flag 1 for pressure, position, time and each requested measurement.')
        qc.official.set(strict and ready)
    revision=(qc.revision(),st.session_state.get('surface_window',10))
    if st.session_state.get('result_revision')!=revision:
        for old in st.session_state.messages:
            if old.get('response',{}).get('query',{}).get('action')!='knowledge':
                old.pop('response',None)
                old.pop('figure',None)
                old['stale']=True
        st.session_state.previous_plan=None
        st.session_state.pop('regional_snapshot',None)
        st.session_state.result_revision=revision
        st.session_state.response_cache={}
        st.session_state.llm_cache={}
    with st.popover('Dataset notes',icon=':material/info:',width='stretch'):
        if use_adjusted:
            st.write('Temperature, salinity, oxygen, nitrate, chlorophyll-a, pH, backscatter, pressure and depth. Derived fields include density, Conservative Temperature, layer depths, oxygen saturation, apparent oxygen utilization and upper-ocean heat content. NOAA provides daily OISST, monthly ERSST, 10 m wind components, wind magnitude, precipitation, latent and sensible heat flux. Specify dates to explore the extended archive from 2005. Availability varies by sensor and year.')
            st.write('Adjusted A/D levels at 0–2,000 dbar with flag 1 for time, position, pressure and each required measurement. Approximate regions use 50–78°E, 5–25°N and 78–96°E, 5–23°N. The boundary at 78°E belongs to the Bay.')
            st.write('Optional local checks exclude temperature and salinity spikes, temperatures outside depth-dependent limits, salinity outside 20–42 and negative oxygen, chlorophyll or backscatter. These can also exclude real extremes.')
        else:
            st.write('Original raw measurements. Temperature and salinity coverage is partial in 2025. Unscreened requests bypass QC.')
        st.link_button('Argo flag guidance','https://argo.ucsd.edu/data/how-to-use-argo-files/')
        st.caption('Follow-ups can reuse the previous numerical query. New chat clears that context.')
    st.divider()
    from rag import retrieve, INDEX
    st.html('<div class="label">Research library</div>')
    if INDEX.exists():
        report_path=INDEX.parent/'ingestion_report.json'
        if report_path.exists():
            report=json.loads(report_path.read_text())
            st.caption(f"{report['documents']} sources · {report['chunks']:,} passages · MiniLM + BM25")
        search=st.text_input('Search documents locally',placeholder='Search documents…',icon=':material/search:',label_visibility='collapsed')
        if search:
            hits=retrieve(search)
            if not hits: st.caption('No matching passages.')
            show_sources(hits)
    else:
        st.warning('Run python run.py build_knowledge_base.py to enable retrieval.')
    st.divider()
    with st.popover('Model & privacy',icon=':material/shield:',width='stretch'):
        st.write(os.getenv('GEMINI_MODEL','gemini-3.5-flash-lite'))
        st.caption('Complex requests send Gemini questions, recent plans, answer summaries and selected document excerpts. Simple calculations use no API calls. Full datasets and calculations stay local.')

if not st.session_state.messages:
    st.html("""<section class="hero"><div class="label">Indian Ocean · Argo</div>
    <h1>Explore the ocean</h1>
    <p>Ask about ocean conditions in the Arabian Sea and Bay of Bengal, or explore the research behind them.</p>
    <div class="stats"><span><b>19</b>Fields</span><span><b>2019–2025</b>Default period</span><span><b>2</b>Regions</span></div></section>""".replace("19</b>Fields","26</b>Fields" if use_adjusted else "5</b>Parameters"))
else:
    st.html('<div class="label">FloatChat V8 &nbsp; / &nbsp; Indian Ocean</div>')
    st.subheader('Research conversation')
if use_adjusted and not st.session_state.messages and (ROOT/'Data/v8_inventory/manifest.json').exists():
    st.caption('V10 · Ask for 2026 explicitly to use the separate partial-year Argo extracts. Use “shared months” or “equal weight per float” to check a regional mean.')
missing=[name for name in ('incois_clean.parquet','doxy_clean.parquet','master_argo.parquet','cleaning_report.csv') if not (ROOT/'Data'/'processed'/name).is_file()]
if missing and not use_adjusted:
    st.error('Missing local data files: '+', '.join(missing))
    # Live Argo questions come from the separate service and need none of these files.
    if not argo_connector.enabled(): st.stop()
if not os.getenv('GEMINI_API_KEY'):
    st.info('Offline mode. Local calculations and indexed reference notes are available in Adjusted Argo.')
selected=None
if not st.session_state.messages:
    st.html('<div class="section"><strong>Start exploring</strong><small>Select a question to run it</small></div>')
    cards=[
        ('device_thermostat','Temperature trends','Monthly changes in the Bay of Bengal',EXAMPLES[2]),
        ('water_drop','Dissolved oxygen','Arabian Sea at 100 dbar in 2022',EXAMPLES[0]),
        ('compare_arrows','Compare regions','Salinity in both seas at 100 dbar',EXAMPLES[1]),
        ('map','Float locations','Map Arabian Sea floats in 2022',EXAMPLES[4]),
        ('monitoring','Multiple variables','Compare temperature and salinity','Compare temperature and salinity in both seas between 100 and 200 metres in 2022.'),
        ('menu_book','Research library','How do Argo floats work?','How do Argo floats measure ocean properties?'),
        ('scatter_plot','Correlations','Ocean variables in the Arabian Sea',EXAMPLES[3]),
        ('thermostat','Deep water','Temperature at 500 dbar','What was the average temperature at 500 dbar in the Arabian Sea in 2022?'),
        ('waves','Freshwater','Why is surface salinity low in the Bay of Bengal?','Why is surface salinity low in the Bay of Bengal?')]
    if use_adjusted:
        cards.extend([
            ('water','Mixed layer','Depth of the mixed layer','What was the median mixed layer depth in the Arabian Sea in 2024?'),
            ('thermostat','Ocean heat','Upper-ocean heat storage','Mean upper 100 m heat content in the Bay of Bengal in 2023'),
            ('timeline','Surface temperature','NOAA monthly data','Show yearly mean NOAA sea surface temperature in both seas'),
            ('science','Water chemistry','Apparent oxygen utilization','Mean apparent oxygen utilization at 120 dbar in the Arabian Sea in 2024'),
            ('trending_up','Trend','Compare annual means','Calculate the linear trend of annual mean salinity at 150 dbar in the Bay of Bengal from 2019 to 2025')])
    def prompt_card(index):
        icon,title,description,prompt=cards[index]
        if st.button(f'**{title}**  \n{description}',icon=f':material/{icon}:',key=f'prompt_{index}',width='stretch',help=prompt):
            return prompt
    for row in (0,3):
        for j,col in enumerate(st.columns(3)):
            with col:
                selected=prompt_card(row+j) or selected
    with st.expander('More research questions'):
        for index in range(6,len(cards)):
            if st.button(cards[index][-1],key=f'extra_{index}',icon=':material/arrow_outward:'):
                selected=cards[index][-1]

for i,entry in enumerate(st.session_state.messages):
    with st.chat_message('user'): st.write(entry['question'])
    if entry.get('stale'):
        st.info('Previous calculation hidden because the data or screening rules changed.')
        if st.button('Run again with current settings',key=f'refresh_{i}'):
            selected=entry['question']
    else:
        show_response(entry,i)
question=st.chat_input('Ask FloatChat about the ocean…') or selected
if question and question.strip():
    entry={'question':question.strip()}
    with st.chat_message('user'): st.write(entry['question'])
    with st.spinner('Analyzing your question…'):
        try:
            bot=FloatChat(Conversation(st.session_state.previous_plan))
            if st.session_state.previous_plan and st.session_state.messages:
                bot.last_response=st.session_state.messages[-1].get('response')
                bot.regional_snapshot=st.session_state.get('regional_snapshot')
            bot.surface_window=st.session_state.get('surface_window',10)
            if st.session_state.messages:
                bot.previous_live=(st.session_state.messages[-1].get('response') or {}).get('live')
            bot.responses=st.session_state.setdefault('response_cache',{})
            bot._gemini_cache=st.session_state.setdefault('llm_cache',{})
            try:entry['response']=bot.ask(entry['question'])
            finally:
                if bot.client is not None:bot.client.close()
            st.session_state.previous_plan=bot.conversation.previous
            st.session_state.regional_snapshot=getattr(bot,'regional_snapshot',None)
        except Exception as exc: entry['error']=safe_error(exc)
        if 'response' in entry:
            try:
                fig=None if entry['response']['query']['action'] in ('analysis','knowledge','multi_statistics') else create_chart(entry['response'])
                if fig is not None: entry['figure']=fig.to_json()
            except Exception as exc: entry['chart_error']=safe_error(exc)
    st.session_state.messages.append(entry)
    st.rerun()
