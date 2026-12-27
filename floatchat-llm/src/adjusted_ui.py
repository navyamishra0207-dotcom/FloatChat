"""Compact display and exports for validated adjusted-data plans."""
import streamlit as st
import pandas as pd
import plotly.express as px
import json
from pathlib import Path
from analytics import NAMES,region_name,UNITS

def regional_chart(df,stat,title):
    name=stat.capitalize()+' '+title
    colors={'Arabian Sea':'#1675CA','Bay of Bengal':'#0B9488'}
    fig=px.bar(df,x='region',y=stat,color='region',color_discrete_map=colors,
               text=stat,custom_data=['count'],labels={'region':'Region',stat:name})
    fig.update_traces(texttemplate='%{y:.5g}',textposition='outside',cliponaxis=False,
                      hovertemplate='<b>%{x}</b><br>'+name+' · %{y:.5g}<br>%{customdata[0]:,} samples<extra></extra>')
    fig.update_layout(showlegend=False,bargap=.48,xaxis_title=None,yaxis_title=name)
    fig.update_yaxes(rangemode='tozero')
    return fig

def level_chart(results):
    """Share one vertical scale only for like-for-like summaries at distinct levels."""
    if len(results)<2:return
    from assistant_engine import scope
    first=results[0]['plan']
    axis=next((k for k in ('pressure','depth') if k in first),None)
    stat=first['statistic']
    if not axis or first['kind']!='summary' or stat not in ('mean','median') or first['group_by'] not in ([],['region']):return
    if len(first['variables'])!=1:return
    if not first['group_by'] and len(first['regions'])!=1:return
    data=[]
    seen=set()
    for result in results:
        t=result['plan']
        if axis not in t or t[axis] in seen or dict(t,**{axis:first[axis]})!=first:return
        seen.add(t[axis])
        out=result['outputs'][0]
        if not out['rows'] or any(row.get(stat) is None for row in out['rows']):return
        level=scope(dict(t,regions=[],months=[],conditions=[])).split(' · ')[0]
        for row in out['rows']:
            region=region_name(row['region']) if 'region' in row else t['regions'][0]
            data.append(dict(level=level,region=region,value=row[stat],samples=row['count']))
    name=stat.capitalize()+' '+NAMES[out['variable']]+(' ('+out['unit']+')' if out['unit'] else '')
    return px.bar(pd.DataFrame(data),x='level',y='value',color='region',text='value',barmode='group',
                  color_discrete_map={'Arabian Sea':'#1675CA','Bay of Bengal':'#0B9488'},
                  labels={'level':axis.capitalize(),'region':'Region','value':name},hover_data=['samples']
                  ).update_traces(texttemplate='%{y:.5g}')

from functools import lru_cache

@lru_cache(maxsize=1)
def _papers(path,stamp):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def paper_metadata(hit):
    source=hit.get('source','')
    path=Path(__file__).resolve().parents[1]/'knowledge_base'/'papers.json'
    if not source.startswith('research_papers/') or not path.exists():return {}
    return _papers(path,path.stat().st_mtime_ns).get(source,{})

def source_label(hit):
    from urllib.parse import urlsplit
    domain=urlsplit(hit.get('url') or '').hostname or ''
    domain=domain.removeprefix('www.')
    labels={'argo.ucsd.edu':'Argo','science.nasa.gov':'NASA Earth Observatory',
            'usgs.gov':'USGS','dataintheclassroom.noaa.gov':'NOAA',
            'tos.org':'Oceanography','marineheatwaves.org':'Marine Heatwaves International Working Group'}
    if hit.get('title'):return hit['title']
    meta=paper_metadata(hit)
    if meta.get('title'):
        return meta['title']+(f" ({meta['year']})" if meta.get('year') else '')
    title=hit['source'].split('/')[-1].rsplit('.',1)[0].removesuffix('-summary').replace('-',' ').replace('_',' ')
    return ' · '.join(filter(None,[labels.get(domain,domain),title]))

def display(response,index):
    st.markdown(response['answer'])
    if response.get('approved'):st.caption('Using an approved local calculation.')
    for i,hit in enumerate(response['sources'],1):
        if not hit.get('evidence'):continue
        page=hit.get('page')
        with st.expander(f"[{i}] {source_label(hit)}"+(f' · page {page}' if page else '')):
            if hit.get('url'):
                url=hit['url']
                if page and '#' not in url and '.pdf' in url.lower():url+=f'#page={page}'
                st.link_button('Original source',url)
                doi=paper_metadata(hit).get('doi','')
                if doi and doi.startswith('https://doi.org/'):st.link_button('Publication DOI',doi)
            if hit['source'].endswith('-summary.txt'):st.caption('Paraphrased reference note. Open the original to check wording.')
            if hit.get('spans'):
                matched=sum(s['kind']=='indexed passage' for s in hit['spans'])
                if matched:st.caption(f"{matched} of {len(hit['spans'])} excerpts located in the indexed document. Matching wording alone cannot confirm interpretation.")
                if hit.get('claims'):st.markdown('\n\n'.join(hit['claims']))
            for q in hit['evidence']:st.text(q)
            if hit.get('text') and hit.get('evidence')!=[hit['text']]:
                st.caption('Surrounding source passage')
                st.text(hit['text'])
    if not response['result']:return
    graph_only=response.get('graph_only',False)
    combined=level_chart(response['result'])
    plotted=combined is not None
    if plotted:
        st.plotly_chart(combined,width='stretch',key=f'adj_levels_{index}')
    for j,result in enumerate(response['result']):
        t=result['plan']
        for k,o in enumerate(result['outputs']):
            key=f'adj_{index}_{j}_{k}'
            df=pd.DataFrame(o['rows'])
            if df.empty or not df['count'].sum():continue
            if 'region' in df:df['region']=df.region.map(region_name)
            title=NAMES[o['variable']] if t['kind']!='correlation' else ' and '.join(NAMES[v] for v in t['variables'])
            audit=o.get('sensitivity')
            if t.get('crossing'):title=f"{t['crossing'].title()} {t['target']:g} °C crossing"
            if audit:
                title+=' · per '+t['weighting']
                if t['common']:title+=' · shared months'
                if t['delayed']:title+=' · delayed mode'
            groups=t['group_by']
            stat=t['statistic']
            kind=t['kind']
            if kind=='inverse':
                title=NAMES[t['output']].capitalize()+' ('+o['unit']+') for '+title
            elif kind!='correlation' and stat not in ('count','floats','profiles','months_observed') and o['unit']:title+=' ('+o['unit']+')'
            if len(response['result'])>1:
                from assistant_engine import scope
                if scope(t):title+=' · '+scope(t)
            if stat=='percentile':
                title=f"({t['percentile']:g}%) "+title
            points=pd.DataFrame(o.get('points',[]))
            chart=None
            if kind=='inverse':
                hist=pd.DataFrame(o['histogram'])
                hist.region=hist.region.map(region_name)
                hist['share']=100*hist['count']/hist.groupby('region')['count'].transform('sum')
                chart=px.bar(hist,x=hist.start+12.5,y='share',color='region',barmode='group',
                    custom_data=['start','end','count'],labels={'share':'Share of regional matches (%)','region':'Region'})
                chart.update_xaxes(title=f"{NAMES[t['output']].title()} ({o['unit']}) · 25 {o['unit']} intervals")
                chart.update_traces(hovertemplate='%{customdata[0]}–%{customdata[1]} · %{customdata[2]} matches · %{y:.2f}%')
            elif kind=='correlation' and o.get('pairs'):
                a,b=t['variables']
                pairs=pd.DataFrame(o['pairs'])
                def axis_label(v):return NAMES[v]+(' ('+UNITS[v]+')' if UNITS[v] else '')
                chart=px.scatter(pairs,x=a,y=b,color='sample_depth',color_continuous_scale='Viridis',
                    labels={a:axis_label(a),b:axis_label(b),'sample_depth':'Depth (m)'},opacity=.6)
                chart.update_traces(marker_size=5)
                if len(pairs)<df['count'].sum():st.caption('The chart shows a subset. The correlation uses all paired observations.')
            elif kind=='profile':
                chart=px.line(points,x='reading',y='depth_m',labels={'reading':title,'depth_m':'Depth (m)'}).update_yaxes(autorange='reversed')
            elif kind=='map':
                if len(points)>=20000:st.caption('Showing the earliest 20,000 locations.')
                st.map(points)
                plotted=True
            elif kind=='summary' and groups==['region'] and len(df)==1 and stat in df:
                st.info(f"Only the {df.iloc[0]['region']} has eligible samples. No two-region chart is available.")
            elif graph_only and kind=='summary' and len(df)==1 and stat in df and df[stat].notna().all():
                label=' / '.join(t['regions']) or 'Selected observations'
                chart=px.bar(df.assign(Scope=label),x='Scope',y=stat,text_auto='.5g',labels={stat:stat+' '+title})
            elif kind in ('summary','rank') and groups==['region'] and len(df)>=2:
                chart=regional_chart(df,stat,title)
                if o.get('common_months')==0:
                    chart.update_layout(title_text='Separate periods · no shared months',title_font_size=13)
                if stat=='mean' and o.get('sensitivity'):
                    method=o['sensitivity'].get('weighting','reading')
                    caption='Area-weighted sampled cells' if method=='grid' else 'Equal weight per '+method
                    if not o['sensitivity'].get('common_months'):caption+=' · No shared months'
                    elif o['sensitivity'].get('reversal') or any('ranking' in w for w in o.get('warnings',[])):caption+=' · Ordering changes with weighting'
                    chart.update_layout(title_text=caption,title_font_size=13)
            elif kind in ('summary','rank') and len(df)>=2:
                axis=[g for g in groups if g!='region']
                if len(axis)==1 and axis[0] in ('day','year','month','calendar_month','depth_band') and kind!='rank':
                    chart=px.scatter(df.sort_values(axis),x=axis[0],y=stat,color='region' if 'region' in groups else None,labels={stat:stat+' '+title,'depth_band':'Start of 50 m band'})
                elif axis:
                    df['Group']=df[groups].astype(str).agg(' · '.join,axis=1)
                    chart=px.bar(df,x='Group',y=stat,labels={stat:stat+' '+title})
            if chart is not None and combined is None:
                plotted=True
                st.plotly_chart(chart.update_layout(height=325,margin=dict(t=10,b=15)),width='stretch',key=key)
            if o.get('result_id'):
                st.caption(title)
            if o.get('conditioned'):
                bands=pd.DataFrame(o['conditioned'])
                st.caption('Paired readings within ±5 m of each depth. Gaps indicate insufficient pairs.')
                st.plotly_chart(px.scatter(bands,x='depth_m',y='correlation',size='pairs',hover_data=['floats'],range_y=[-1,1],labels={'depth_m':'Depth (m)','correlation':'Pearson r'}),key=key+'depth')
                if not graph_only:st.dataframe(bands,hide_index=True)
            if graph_only:continue
            if o.get('monthly_diagnostics'):
                with st.expander('Monthly correlations and seasonal adjustment'):
                    x,y=t['variables']
                    st.caption(f"Positive lag pairs {NAMES[x]} with later {NAMES[y]}. Equal weight per matched month, using monthly averages of complete pairs. Anomalies subtract the calendar-month mean where at least three years were sampled. We require six matched months. Missing months stay missing.")
                    lags=pd.DataFrame(o['monthly_diagnostics'])
                    st.dataframe(lags,hide_index=True)
                    st.download_button('Download correlations',lags.to_csv(index=False),'lags_'+o['result_id']+'.csv','text/csv',key=key+'lags')
            if o.get('qc_audit'):
                with st.expander('Sensor checks by float and data mode'):
                    qc=pd.DataFrame(o['qc_audit'])
                    st.caption('QC-1 estimates before local sign screening. Compare the full mean with the mean after excluding negative estimates. Negative error metadata are counted separately.')
                    st.dataframe(qc,hide_index=True)
                    st.download_button('Download sensor checks',qc.to_csv(index=False),'qc_'+o['result_id']+'.csv','text/csv',key=key+'qc')
            if audit and audit['regions']:
                with st.expander('Sampling coverage and sensitivity'):
                    data=pd.DataFrame([dict(region=region_name(r),**v) for r,v in audit['regions'].items()])
                    st.caption('Grid estimates weight sampled 1° cells by area. Omit-one limits omit each float in turn from the reading mean. Means with equal weight per reading, profile, float or calendar month. The shared-month mean first restricts both samples to overlapping year-months.')
                    st.dataframe(data,hide_index=True)
                    if len(data)>1:st.caption(f"{audit['common_months']} shared calendar months")
                    if data.negative_errors.sum() or data.unknown_errors.sum():
                        st.caption('Some error metadata are missing or negative. These fields were not used as uncertainty bounds.')
                    if audit['locations']:
                        st.caption('Profile coverage by 1° cell · longitude versus latitude')
                        st.scatter_chart(pd.DataFrame(audit['locations']),x='longitude',y='latitude',size='profiles',color='region')
                    if o.get('sampling',{}).get('gap'):
                        lo,hi=o['sampling']['gap']
                        st.write(f"Approximate 95% float bootstrap interval for the reading-weighted difference (Arabian Sea minus Bay of Bengal) · {lo:.4g} to {hi:.4g} {o['unit']}")
                    st.download_button('Download sampling audit',data.to_csv(index=False),'sampling_'+o['result_id']+'.csv','text/csv',key=key+'audit')
            if len(df)>2 and kind not in ('inverse','map','profile'):
                cols=groups+([c for c in df if ' vs ' in c] if kind=='correlation' else ['first_day','last_day','floats'] if kind=='coverage' else [stat])
                st.dataframe(df[list(dict.fromkeys(cols+['count']))],hide_index=True,width='stretch')
            if o['truncated'] and kind!='rank':st.caption('Only the first 1,000 groups are shown and exported.')
            if o['source'] not in ('monthly','environment') and df.floats.min()<=2:st.caption('Some results rely on only one or two floats. Regional coverage is limited.')
            with st.expander(f'{title} · data and methods'):
                st.caption(('NOAA ERSSTv5 · 2° grid' if o['source']=='monthly' else 'NOAA regional grids' if o['source']=='environment' else response['screening'])+' · UTC · '+o['source'])
                manifest=Path(__file__).resolve().parents[1]/'Data'/'argo_qc'/'regional_files.json'
                if manifest.exists() and o.get('files'):
                    paths=json.loads(manifest.read_text())
                    extension=manifest.parent.parent/'v8_inventory'/'manifest.json'
                    if o['source']=='prof':extension=manifest.parent.parent/'v9_core'/'manifest.json'
                    if t.get('start','').startswith('2026') and extension.exists():
                        paths.update({n:v['url'].split('.fr/')[-1].split('.com/pub/')[-1] for n,v in json.loads(extension.read_text())['files'].items()})
                    historical=manifest.parent.parent/'historical'
                    for kind in ('prof','Sprof'):
                        if (historical/(kind+'.json')).exists():
                            paths.update(json.loads((historical/(kind+'.json')).read_text()))
                    sources=pd.DataFrame([dict(file=f,source='https://data-argo.ifremer.fr/'+paths[f]) for f in o['files'] if f in paths])
                    if not sources.empty:
                        st.dataframe(sources,hide_index=True,column_config={'source':st.column_config.LinkColumn('Argo NetCDF',display_text='Source file')})
                if o['source']=='environment':
                    st.write('Regional grid-cell means use cosine of latitude and an ocean mask from the nearest 2005 OISST center. Coastal cells may include land. Time averages weight each available daily SST or monthly atmospheric estimate equally. Wind magnitude is computed from monthly mean components within each cell.')
                    st.write('Files',o['files'])
                elif o['source']=='monthly':
                    st.write('Monthly SST uses ocean cells weighted by cosine of latitude. Each monthly regional estimate has equal weight over time.')
                elif o['source']=='diagnostics':
                    st.write('One estimate per eligible profile. Mixed layer depth uses a 0.03 kg/m³ density increase relative to 10 m. Layer gradients use adjacent samples 1–25 m apart at midpoints from 10 to 300 m. Heat content integrates Conservative Temperature relative to 0 °C over 0–100 m with constant reference density.')
                elif t.get('crossing'):st.write(f"One {t['crossing']} crossing per profile, maximum level spacing {t['max_gap']:g} m. Histogram counts eligible profiles.")
                elif t.get('weighting')=='grid':st.write('Occupied 1° cells are weighted by cosine of their central latitude.')
                elif audit:st.write('The mean gives equal weight per '+t['weighting']+'. Other summary statistics describe the individual readings.')
                else:st.write('Means weight every sampled level equally. Sampling density varies across floats and months. Missing periods are omitted. Inverse results use matching readings without interpolation. Correlations use complete levels from the same file.')
                st.dataframe(df,hide_index=True)
                export=points if not points.empty else df
                if o.get('result_id'):export=export.assign(result_id=o['result_id'],filters=json.dumps(t),screening=response.get('screening',''),warnings=' | '.join(filter(None,[o.get('sampling_warning'),*o.get('warnings',[])])))
                st.download_button('Download CSV',export.to_csv(index=False),'floatchat.csv','text/csv',key=key+'csv')
    if graph_only:
        if not plotted:st.info('There are no comparable values to plot. Try grouping by region, year or month.')
        return
    with st.expander('Calculation details'):
        for item in response['result']:
            for output in item['outputs']:
                if output.get('result_id'):st.caption(f"Result {output['result_id']} · {NAMES.get(output.get('variable'),item['plan']['kind'])}")
        if not st.session_state.get('brief',True):
            st.caption(f"Gemini calls for this turn · {response.get('calls',0)}")
            review=response.get('evidence_review')
            if review:
                st.caption(f"{review['cited_sources']} distinct source links · {review['summaries']} reference notes · {review['verified_spans']} excerpts matched to indexed documents")
            if response.get('timings_s'):
                st.caption('Seconds by stage (some stages overlap)')
                st.json(response['timings_s'],expanded=False)
            for item in response['result']:
                for output in item['outputs']:
                    if output['rows'] and output['source'] not in ('monthly','environment'):
                        row=output['rows'][0]
                        if len(output['rows'])==1 or item['plan']['kind']=='inverse':
                            st.caption(f"{row['count']:,} samples · {row['profiles']:,} profiles · {row['floats']:,} floats")
        st.json(response['query'])
        st.download_button('Download results',json.dumps(response,ensure_ascii=False),'floatchat.json','application/json',key=f'adj_json_{index}')
