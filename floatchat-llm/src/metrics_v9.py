"""Best-effort local performance metrics. No text, identifiers or model payloads."""
import sqlite3,time
from contextlib import closing
from pathlib import Path
DB=Path(__file__).resolve().parents[1]/'Data'/'runtime'/'metrics.sqlite'

def measured(bot,question,answer):
    start=time.monotonic()
    result=None
    before=getattr(bot,'calls',0)
    try:
        result=answer(bot,question)
        return result
    finally:
        elapsed=round(time.monotonic()-start,3)
        if result is not None:result['elapsed_s']=elapsed
        try:
            with closing(sqlite3.connect(DB,timeout=.15)) as db,db:
                db.execute('create table if not exists turns(at real,seconds real,calls int,reused int,category text)')
                r=result or {}
                kind='error' if result is None else 'mixed' if r.get('result') and r.get('sources') else 'numeric' if r.get('result') else 'science' if r.get('sources') else 'other'
                db.execute('insert into turns values (?,?,?,?,?)',(time.time(),elapsed,getattr(bot,'calls',0)-before,int(bool(r.get('reused'))),kind))
                db.execute('delete from turns where rowid <= (select max(rowid)-10000 from turns)')
        except (OSError,sqlite3.Error):pass
