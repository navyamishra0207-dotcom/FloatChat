"""FloatChat Plotly charts. No API key or LLM required for plotting."""
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
import query_engine as qe

LABELS = {'temperature':'Temperature','salinity':'Salinity','doxy':'Dissolved oxygen','pressure':'Pressure','depth_m':'Depth'}
UNITS = {'temperature':'°C','salinity':'PSU','doxy':'µmol/kg','pressure':'dbar','depth_m':'m'}
COLORS = {'ARABIAN_SEA':'#0077B6','BAY_OF_BENGAL':'#E09F3E'}

def region_name(r):
    return r.replace('_',' ').title()

def label(v):
    return f'{LABELS[v]} ({UNITS[v]})'

def finish(fig,title,note=''):
    fig.update_layout(title=title,template='plotly_white',height=500,margin=dict(l=65,r=35,t=75,b=100),legend_title_text='Region')
    if note:
        fig.add_annotation(text=note,x=0,y=-0.19,xref='paper',yref='paper',showarrow=False,xanchor='left',font=dict(size=11,color='#64748b'))
    return fig

def empty(title):
    fig=go.Figure(); fig.add_annotation(text='No qualifying observations',x=.5,y=.5,xref='paper',yref='paper',showarrow=False)
    return finish(fig,title)

def time_series_chart(result):
    v=result['variable']; df=pd.DataFrame(result['rows']); title=f'{LABELS[v]} over time'
    if df.empty or not df['count'].gt(0).any(): return empty(title)
    fig=go.Figure()
    for r,g in df.groupby('region'):
        g=g.sort_values('period'); c=COLORS.get(r,'#0077B6')
        fig.add_trace(go.Scatter(x=g.period,y=g['mean'],mode='lines+markers',name=region_name(r),connectgaps=False,line=dict(color=c),marker=dict(color=c,symbol=['diamond-open' if n<30 else 'circle' for n in g['count']],size=8),customdata=g[['count','min','max','status','excluded_count']].values,hovertemplate='%{x}<br>Mean: %{y:.2f}<br>Count: %{customdata[0]}<br>Min: %{customdata[1]:.2f}<br>Max: %{customdata[2]:.2f}<br>%{customdata[3]}<br>Excluded: %{customdata[4]}<extra></extra>'))
    fig.update_xaxes(type='category',title='Period'); fig.update_yaxes(title=label(v))
    return finish(fig,title,'Gaps = no qualifying data; open diamonds = fewer than 30 observations.')

def regional_chart(result):
    entries=[(r,s) for r,s in result.items() if s['count']>0]; title='Regional mean comparison'
    if not entries: return empty(title)
    v=entries[0][1]['variable']; fig=go.Figure()
    for r,s in entries:
        fig.add_bar(x=[region_name(r)],y=[s['mean']],name=region_name(r),marker_color=COLORS.get(r,'#0077B6'),text=[f"{s['mean']:.2f}"],textposition='auto',customdata=[[s['count'],s['excluded_count']]],hovertemplate='%{x}<br>Mean: %{y:.2f}<br>Count: %{customdata[0]}<br>Excluded: %{customdata[1]}<extra></extra>')
    fig.update_yaxes(title=label(v),rangemode='tozero')
    missing=[region_name(r) for r,s in result.items() if not s['count']]
    return finish(fig,title,'Observation-weighted means.'+(' No data: '+', '.join(missing) if missing else ''))

def profile_chart(df,variable):
    title=f'{LABELS[variable]} vertical profile'
    if df.empty: return empty(title)
    fig=go.Figure()
    for (platform,cycle,time),g in df.groupby(['platform','cycle','time']):
        g=g.sort_values('depth_m'); fig.add_scatter(x=g[variable],y=g.depth_m,mode='lines+markers',name=f'{platform} / {cycle} / {time}',customdata=g[['pressure']],hovertemplate='Value: %{x:.2f}<br>Depth: %{y:.2f} m<br>Pressure: %{customdata[0]:.2f} dbar<extra></extra>')
    fig.update_xaxes(title=label(variable)); fig.update_yaxes(title='Depth (m)',autorange='reversed')
    return finish(fig,title,'Depth increases downward; separate traces for distinct profile timestamps.')

def correlation_chart(result):
    title='Matched ocean variable correlations'
    if not result['count']: return empty(title)
    df=pd.DataFrame(result['correlation']); order=['temperature','salinity','doxy','pressure']; df=df.reindex(index=order,columns=order)
    names=[LABELS[v] for v in order]; fig=go.Figure(go.Heatmap(z=df.values,x=names,y=names,zmin=-1,zmax=1,zmid=0,colorscale='RdBu',colorbar=dict(title='Pearson r'),hovertemplate='%{y} vs %{x}: %{z:.3f}<extra></extra>'))
    for i,r in enumerate(names):
        for j,c in enumerate(names):
            val=df.iloc[i,j]; fig.add_annotation(x=c,y=r,text=f'{val:.2f}' if pd.notna(val) else 'N/A',showarrow=False,font=dict(color='white' if pd.notna(val) and abs(val)>.65 else '#222'))
    fig.update_yaxes(autorange='reversed')
    return finish(fig,title,f"Matched observations: {result['count']:,}; excluded: {result['excluded_count']:,}. Correlation is not causation.")

def locations_chart(df,max_points=20000):
    title='Argo float observation locations'
    if df.empty: return empty(title)
    if max_points<1: raise ValueError('max_points must be positive')
    total=len(df); shown=df.sample(max_points,random_state=42) if total>max_points else df
    fig=go.Figure()
    for r,g in shown.groupby('region'):
        fig.add_trace(go.Scattergeo(lat=g.latitude,lon=g.longitude,mode='markers',name=region_name(r),marker=dict(size=5,opacity=.65,color=COLORS.get(r,'#0077B6')),customdata=g[['platform','cycle','time']].astype(str).values,hovertemplate='Float: %{customdata[0]}<br>Cycle: %{customdata[1]}<br>Time: %{customdata[2]}<br>Lat: %{lat:.3f}<br>Lon: %{lon:.3f}<extra></extra>'))
    fig.update_geos(fitbounds='locations',showland=True,showocean=True,landcolor='#e7e5e4',oceancolor='#dbeafe',showcountries=True,projection_type='natural earth')
    return finish(fig,title,f'Showing {len(shown):,} of {total:,} distinct location records'+(' (random sample).' if total>len(shown) else '.')+' Not live tracking.')

def statistics_chart(result):
    v=result['variable']; title=f'{LABELS[v]} statistical range'
    if not result['count']: return empty(title)
    fig=go.Figure(); fig.add_scatter(x=[result['minimum'],result['maximum']],y=['Observed range']*2,mode='lines+markers',line=dict(width=5,color='#94a3b8'),name='Min–max')
    for key,color in [('minimum','#64748b'),('mean','#0077B6'),('median','#E09F3E'),('maximum','#64748b')]:
        fig.add_scatter(x=[result[key]],y=['Observed range'],mode='markers',marker=dict(size=13,color=color,symbol='diamond' if key=='median' else 'circle'),name=key.title(),hovertemplate=key.title()+': %{x:.2f}<extra></extra>')
    fig.update_xaxes(title=label(v)); fig.update_yaxes(showticklabels=False)
    return finish(fig,title,f"Observations: {result['count']:,}; excluded: {result['excluded_count']:,}. Range is not a confidence interval.")

def inverse_chart(result):
    dim='Depth' if result['output']=='depth_m' else 'Pressure'
    u='m' if dim=='Depth' else 'dbar'
    bins=pd.DataFrame(result['histogram'])
    fig=go.Figure()
    for region,g in bins.groupby('region'):
        total=int(g['count'].sum())
        fig.add_bar(x=(g.start+g.end)/2,y=g['count'],name=region_name(region).replace(' Of ',' of '),
                    marker_color=COLORS.get(region,'#007771'),
                    customdata=list(zip(g.start,g.end,100*g['count']/total)),
                    hovertemplate='%{customdata[0]}–%{customdata[1]} '+u+'<br>%{y:,} observations<br>%{customdata[2]:.1f}% of regional matches<extra>%{fullData.name}</extra>')
    fig.add_vrect(x0=result['q1'],x1=result['q3'],fillcolor='#008477',opacity=.09,line_width=0,layer='below')
    fig.add_vline(x=result['median'],line_dash='dot',line_color='#16354a')
    fig.update_layout(barmode='group',legend=dict(orientation='h',y=-.25))
    fig.update_xaxes(title=f'{dim} ({u})',rangemode='tozero')
    fig.update_yaxes(title='Matching observations',rangemode='tozero')
    return finish(fig,dim+' distribution','25 '+u+' bins · shaded area = middle 50% · dotted line = combined median')

def create_chart(response):
    """Accept FloatChat.ask() response; return Figure or None for non-data queries."""
    q=response['query']; result=response['result']; action=q['action']
    if action=='inverse_query':
        return inverse_chart(result) if result.get('histogram') else None
    if action in ('clarify','unsupported','knowledge','extreme_value','rank_values') or 'message' in result: return None
    funcs={'statistics':statistics_chart,'advanced_statistics':statistics_chart,'advanced_time_series':time_series_chart,'compare_regions':regional_chart,'time_series':time_series_chart,'correlation':correlation_chart}
    if action in funcs: return funcs[action](result)
    # Retrieve complete local data, not the 100-row Gemini preview.
    args={k:v for k,v in q.items() if k not in ('action','variable','message','knowledge_question') and v is not None}; variable=q['variable']
    if action=='vertical_profile': return profile_chart(qe.vertical_profile(variable,**args),variable)
    if action=='float_locations':
        from llm_engine import ADV
        if set(args)&ADV:
            # Advanced maps deferred; do not silently plot different filters.
            return None
        return locations_chart(qe.float_locations(variable,**args))
    raise ValueError('Unknown chart action')

if __name__=='__main__':
    out=Path(__file__).resolve().parents[1]/'reports/charts'; out.mkdir(parents=True,exist_ok=True)
    filters=dict(region='Arabian Sea',year=2022,pressure=100)
    profile_rows=qe.query_data('temperature',region='Arabian Sea',year=2022)
    if profile_rows.empty: profile=profile_rows
    else:
        first=profile_rows.iloc[0]; profile=qe.vertical_profile('temperature',int(first.platform),int(first.cycle),region='Arabian Sea',year=2022)
    del profile_rows
    ts=qe.time_series('temperature',region='Bay of Bengal',year=2023,pressure=100)
    charts=[('statistics',statistics_chart(qe.statistics('doxy',**filters))),('regional_comparison',regional_chart(qe.compare_regions('salinity',year=2022,pressure=100))),('time_series',time_series_chart({'variable':'temperature','rows':qe.json_records(ts)})),('vertical_profile',profile_chart(profile,'temperature')),('correlation',correlation_chart(qe.correlation(region='Arabian Sea',year=2022))),('float_locations',locations_chart(qe.float_locations('temperature',region='Arabian Sea',year=2022)))]
    for name,fig in charts:
        path=out/f'{name}.html'; fig.write_html(str(path),include_plotlyjs=True); print('Saved:',path)
    print('Open the HTML files in your browser.')
