"""Process-wide Gemini admission control for one local workspace. Never persist payloads."""
import os,sqlite3,time,re
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
from contextlib import closing

DB=Path(__file__).resolve().parents[1]/'Data'/'runtime'/'gemini.sqlite'
PACIFIC=ZoneInfo('America/Los_Angeles')

class QuotaPause(ConnectionError):
    code=429
    def __init__(self,reason,until):
        self.reason,self.until=reason,until
        super().__init__(reason)

def day_bounds(now):
    start=datetime.fromtimestamp(now,PACIFIC).replace(hour=0,minute=0,second=0,microsecond=0)
    return start.timestamp(),(start+timedelta(days=1)).timestamp()

def connect():
    DB.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(DB,timeout=30)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS attempts(at REAL,tokens INTEGER,actual INTEGER);
        CREATE INDEX IF NOT EXISTS attempt_time ON attempts(at);
        CREATE TABLE IF NOT EXISTS queue(id INTEGER PRIMARY KEY AUTOINCREMENT,expires REAL);
        CREATE TABLE IF NOT EXISTS pause(reason TEXT PRIMARY KEY,until REAL);
    """)
    return db

def estimate(kwargs):
    # Upper budget for text requests, including schema and Gemini framing.
    cfg=kwargs.get('config')
    payload=str(kwargs.get('contents',''))+str(cfg.model_dump(exclude_none=True) if hasattr(cfg,'model_dump') else cfg)
    return len(payload.encode('utf8'))+256

def pause(reason,until):
    with closing(connect()) as db,db:
        db.execute('INSERT INTO pause VALUES(?,?) ON CONFLICT(reason) DO UPDATE SET until=max(until,excluded.until)',(reason,until))

def daily_exhausted():
    now=time.time()
    with closing(connect()) as db:
        limit=int(os.getenv('GEMINI_RPD','0'))
        if limit and db.execute('select count(*) from attempts where at>=?',(day_bounds(now)[0],)).fetchone()[0]>=limit:
            return True
        return bool(db.execute("select 1 from pause where reason='daily' and until>?",(now,)).fetchone())

def wait_for_slot(tokens=0):
    tpm=int(os.getenv('GEMINI_TPM','200000'))
    rpd=int(os.getenv('GEMINI_RPD','0'))
    if tokens>min(tpm,int(os.getenv('GEMINI_MAX_INPUT_BUDGET','95000'))):
        raise QuotaPause('request too large',0)
    with closing(connect()) as db:
        deadline=time.time()+int(os.getenv('GEMINI_QUEUE_SECONDS','120'))
        with db:
            job=db.execute('insert into queue(expires) values(?)',(deadline,)).lastrowid
        try:
            while True:
                with db:
                    db.execute('begin immediate')
                    now=time.time()
                    start,end=day_bounds(now)
                    db.execute('delete from queue where expires<=?',(now,))
                    db.execute('delete from attempts where at<?',(now-8*86400,))
                    if now>=deadline:raise QuotaPause('queue timeout',now)
                    if rpd and db.execute('select count(*) from attempts where at>=?',(start,)).fetchone()[0]>=rpd:
                        raise QuotaPause('daily',end)
                    blocked=db.execute('select reason,until from pause where until>? order by until desc limit 1',(now,)).fetchone()
                    if blocked and (blocked[0]=='daily' or blocked[1]>=deadline):raise QuotaPause(*blocked)
                    delay=blocked[1]-now if blocked else 0
                    if db.execute('select min(id) from queue').fetchone()[0]!=job:
                        delay=max(.5,delay)
                    else:
                        rows=db.execute('select at,tokens from attempts where at>? order by at',(now-60,)).fetchall()
                        if rows:
                            delay=max(delay,5.05-(now-rows[-1][0]))
                            if len(rows)>=12 or sum(x[1] for x in rows)+tokens>tpm:
                                delay=max(delay,60.05-(now-rows[0][0]))
                        if delay<=0:
                            ticket=db.execute('insert into attempts(at,tokens) values(?,?)',(now,tokens)).lastrowid
                            db.execute('delete from queue where id=?',(job,))
                            return ticket
                time.sleep(min(delay,5.05))
        finally:
            with db:db.execute('delete from queue where id=?',(job,))

def usage(ticket,reply):
    m=getattr(reply,'usage_metadata',None)
    if type(ticket)==int and type(getattr(m,'total_token_count',None))==int:
        with closing(connect()) as db,db:
            db.execute('update attempts set actual=? where rowid=?',(m.total_token_count,ticket))

def backoff(exc,attempt):
    """Parse only quota signals. Don't log provider exception bodies or URIs."""
    if isinstance(exc,QuotaPause):return None
    code=getattr(exc,'code',None)
    details=str(getattr(exc,'details',''))+' '+str(exc)
    now=time.time()
    if code==429 and re.search(r'per.?day|daily|\brpd\b|dayper',details,re.I):
        pause('daily',day_bounds(now)[1])
        return None
    retry=getattr(getattr(exc,'response',None),'headers',{}).get('Retry-After','')
    hint=re.search(r'(?:retry in |retryDelay[^\d]{1,10})(\d+(?:\.\d+)?)s',details,re.I)
    if code==429:
        seconds=max(6*2**attempt,float(retry) if str(retry).isdigit() else 0,float(hint[1]) if hint else 0)
        if not (hint or retry or re.search('minute|rate.limit',details,re.I)):
            # Ambiguous exhaustion must not trigger an immediate retry.
            if 'quota' in details.lower():pause('quota',now+60)
            return None
        pause('minute',now+seconds)
        return seconds if seconds<=90 else None
    if code in (500,502,503,504) or isinstance(exc,TimeoutError):return 2**(attempt+1)

def recent_count():
    with closing(connect()) as db:
        return db.execute('select count(*) from attempts where at>?',(time.time()-60,)).fetchone()[0]
