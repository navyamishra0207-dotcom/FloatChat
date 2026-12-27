"""Offline conversations with independent expected scope and numerical targets."""
import os,json,calendar,hashlib,math,sys,traceback
os.environ['GEMINI_API_KEY']=''
from pathlib import Path
from v8_values import data
from llm_engine import FloatChat
import qc_policy
from conversation_engine import Conversation
qc_policy.adjusted.set(True)
bot=FloatChat()
bot.offline=True
def reset():
    bot.conversation=Conversation()
    bot.responses={}
    bot.last_response=None

def expected(c,turn):
    v=c.get('core','temperature')
    z=c['z']+(17 if turn else 0) if 'core' in c else None
    m=10 if turn==2 and not c.get('core') else list(calendar.month_name).index(c['m'])
    df=data(v,c['year'],'depth_m',z)
    x=df[(df.time.dt.month==m)&(df.region==c['sea'].upper().replace(' ','_'))]
    if z:return len(x),x[v].astype(float).mean()
    x=x.sort_values(['platform','profile_index','depth_m','level_index'])
    keys=[x.platform,x.profile_index]
    prev=x.groupby(keys)[['level_index','depth_m',v]].shift()
    a=x[v].astype(float)-c['target']
    b=prev[v].astype(float)-c['target']
    dz=x.depth_m-prev.depth_m
    y=x.depth_m.where(a.abs()<1e-6,(x.depth_m-a*dz/(a-b)).where((a*b<0)&(dz>0)&(dz<=25)&(prev.level_index-x.level_index).abs().eq(1)))
    depths=y.groupby(keys).agg('max' if turn else 'min').dropna()
    return len(depths),depths.mean()

def cases():
    f=Path('tests/fixtures/v9_holdout.json')
    assert hashlib.sha256(f.read_bytes()).hexdigest()=='98b1ee1ea6e8172df8205b0f211152e969a566a1f44c91e81871ea10e0ee68a6'
    for i,c in enumerate(json.loads(f.read_text(encoding='utf-8-sig'))):
        reset()
        for j,q in enumerate(c['questions']):yield f'{i}.{j}',q,c,j
def probes():
    for name in ('deep','extra','correlation'):
        last=None
        for i,x in enumerate(json.loads(Path(f'reports/V8_{name}_probes.json').read_text(encoding='utf-8-sig'))):
            if x['chat']!=last:reset()
            last=x['chat']
            yield name+str(i+1),x['q'],None,None
if __name__=='__main__':
    count=0
    with Path('reports/V9_'+sys.argv[1]+'.jsonl').open('w',encoding='utf8') as f:
        for k,q,c,j in (cases() if 'hold' in sys.argv[1] else probes()):
            row=dict(id=k,q=q)
            try:
                r=bot.ask(q)
                row.update(answer=r['answer'],query=r['query'],calls=r.get('calls'))
                assert not r.get('calls')
                if c:
                    n,mu=expected(c,j)
                    row.update(n=n,mean=mu if n else None)
                    o=r['result'][0]['outputs'][0]
                    a=next(x for x in o['rows'] if x.get('region','ALL')=='ALL')
                    assert n==a['count'] and (not n or math.isclose(a['mean'],mu,abs_tol=1e-5))
                    if 'core' in c and j==2:assert r['graph_only'] and oid==o['result_id']
                    elif 'core' not in c:assert r['result'][0]['plan']['statistic']=='mean' and (not n or f'{mu:.2f}' in r['answer'])
                    oid=o['result_id']
            except Exception as exc:
                count+=1
                row['error']=type(exc).__name__
                traceback.print_exc()
            print(k,q,row.get('error',row.get('answer','')[:55]),flush=True)
            print(json.dumps(row,default=str),file=f,flush=True)
    if count:raise SystemExit(f'{count} failures')
