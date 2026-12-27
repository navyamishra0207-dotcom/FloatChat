"""Run with --live for Gemini, --fresh to start a new explicit run. Resume by default."""
from v6_cases import cases,Counter
from pathlib import Path
import os,json,re,sys,math
import pandas as pd
from llm_engine import FloatChat
from assistant_engine import answer
from conversation_engine import Conversation
import gemini_pacing as pacing,qc_policy

def smoke():
    turns=[
    ('Why does the Arabian Sea have an oxygen minimum zone? Explain microbial respiration and circulation in detail.',None),
    ('How does ventilation affect it?',0),
    ('What is a barrier layer and how can it modify vertical mixing in the Bay of Bengal?',None),
    ('Explain that in detail',2),
    ('Mean rainfall in the Bay of Bengal in 2012 and explain how river runoff alters surface salinity',None),
    ('What about the previous year?',4),
    ('How can non-photochemical quenching affect a float estimate of chlorophyll near midday?',None),
    ('Explain the difference between sensor drift and a real change in seawater temperature.',None)]
    return [dict(q=q,category='smoke',id=i+1,parent=j) for i,(q,j) in enumerate(turns)]

def challenges():
    turns=[
        ('How can non-photochemical quenching affect a float estimate of chlorophyll near midday?',None),
        ('Could wind-driven coastal upwelling lower sea surface temperature while supporting phytoplankton growth? Explain the link.',None),
        ('How does that change the supply of nutrients?',1),
        ('Why can monthly mean winds underestimate the typical speed when wind direction reverses?',None),
        ('Explain why the mixed layer can be shallower than the isothermal layer after heavy rain.',None)]
    return [dict(q=q,category='smoke',id=i+1,parent=j) for i,(q,j) in enumerate(turns)]

def checks(c,r,reference):
    err=[]
    if 'field' in c:
        v=c['field']
        ref=reference[v,c['region'].upper().replace(' ','_'),c['year']]
        try:
            item,=r['result']
            o,=item['outputs']
            row,=o['rows']
            if not (o['variable']==v and item['plan']['statistic']==c['stat'] and row['count']==ref['count'] and
                math.isclose(row[c['stat']],ref[c['stat']],rel_tol=1e-8,abs_tol=1e-9)):err.append('value')
        except (KeyError,IndexError,ValueError,TypeError):err.append('missing calculation')
        if 'noaa.gov' not in r['answer']:err.append('grid citation')
    if c['category']=='uncertainty' and 'uncertainty' not in r['answer'].lower():err.append('uncertainty')
    if c['category']=='unsupported' and (r.get('result') or '2025' not in r['answer']):err.append('bound')
    if 'anchor' in c or c['category']=='smoke' and c['parent']!=4:
        if c.get('anchor','') not in r['answer'].lower():err.append('topic')
        refs={int(i) for i in re.findall(r'\[(\d+)\]',r['answer'])}
        if not refs:err.append('no reference')
        for i in refs:
            if not 1<=i<=len(r['sources']):err.append('index');continue
            h=r['sources'][i-1]
            if not h.get('url','').startswith('https://') or not h.get('evidence') or not all(' '.join(e.split()) in ' '.join(h['text'].split()) for e in h['evidence']):err.append('quote')
    return err

def main():
    live='--live' in sys.argv
    mode='challenge' if '--challenge' in sys.argv else 'smoke' if '--smoke' in sys.argv else 'eval'
    if '--recheck' in sys.argv:mode='recheck'
    target=Path('reports')/('v6_'+mode+('_live' if live else '_offline')+'.jsonl')
    items=challenges()[-1:] if mode=='recheck' else challenges() if mode=='challenge' else smoke() if mode=='smoke' else cases()
    grid=Path('Data/processed/adjusted/environment.parquet')
    stamp=grid.stat().st_mtime_ns
    frame=pd.read_parquet(grid)
    ref=frame.groupby(['field','region','year']).value.agg(['count','mean','min','max','median']).rename(columns={'min':'minimum','max':'maximum'}).to_dict('index')
    qc_policy.adjusted.set(True);qc_policy.local_checks.set(True)
    bot=FloatChat()
    if live and bot.offline:raise SystemExit('Missing Gemini configuration')
    if not live:bot.offline=True
    completed=[]
    if target.exists() and '--fresh' not in sys.argv:
        completed=[json.loads(line) for line in target.read_text(encoding='utf8').splitlines()]
        if [r['case'] for r in completed]!=items[:len(completed)]:raise SystemExit('Cases changed. Use --fresh after preserving the prior results.')
    if '--fresh' in sys.argv and target.exists():
        import time
        target.rename(target.with_suffix('.'+str(time.time_ns())+'.jsonl'))
    for c in items[len(completed):]:
        if stamp!=grid.stat().st_mtime_ns:raise SystemExit('Source data changed during evaluation. Use --fresh.')
        if live and pacing.daily_exhausted():print('Paused at daily quota',c['id']);break
        bot.conversation=Conversation()
        bot.responses={}
        bot.last_response=None
        if c.get('parent') is not None:bot.conversation.previous=completed[c['parent']]['context']
        before=bot.calls
        try:
            if 'prior' in c:answer(bot,c['prior'])
            r=answer(bot,c['q'])
            errors=checks(c,r,ref)
        except Exception as e:
            r={'answer':'','sources':[]};errors=[type(e).__name__]
        if live and (bot.offline or pacing.daily_exhausted() and errors):
            print('Paused, retry this case on resume',c['id'],getattr(bot,'pause_reason','provider unavailable'));break
        row=dict(case=c,errors=errors,text=r['answer'],sources=[{k:h.get(k) for k in ['source','url','page','evidence']} for h in r.get('sources',[])],calls=bot.calls-before,context=bot.conversation.previous if mode!='eval' else None)
        with target.open('a',encoding='utf8') as f:
            f.write(json.dumps(row,ensure_ascii=False)+'\n')
        completed.append(row)
        if live or len(completed)%50==0:print(len(completed),errors,flush=True)
    print('Total',len(completed),'checks flagged',Counter(r['case']['category'] for r in completed if r['errors']))
    if len(completed)<len(items):sys.exit(2)
    if any(r['errors'] for r in completed):sys.exit(1)
if __name__=='__main__':main()

