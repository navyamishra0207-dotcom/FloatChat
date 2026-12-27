"""Safe reuse of reviewed plans. Never learn a measurement or execute model code."""
import json,sqlite3,re
from contextlib import closing
from contextvars import ContextVar
from pathlib import Path
from analytics import Plan
DB=Path(__file__).resolve().parents[1]/'Data'/'feedback.sqlite'
enabled=ContextVar('use_reviewed',default=False)
def key(q):
    return ' '.join(q.lower().split()).rstrip('?.!')
def connect():
    db=sqlite3.connect(DB,timeout=10)
    db.execute('CREATE TABLE IF NOT EXISTS review(question TEXT PRIMARY KEY, plan TEXT, note TEXT)')
    return db
def save(q,plan,note=''):
    obj=Plan.model_validate(plan) if plan else None
    if obj and (not obj.tasks or obj.message):raise ValueError('Only calculation plans can be approved')
    with closing(connect()) as db,db:
        db.execute('insert or replace into review values(?,?,?)',(key(q),obj.model_dump_json() if obj else None,note[:500]))
def reviewed(q):
    if not enabled.get() or not DB.exists():return
    with closing(connect()) as db:
        row=db.execute('select plan from review where question=?',(key(q),)).fetchone()
    if row and row[0]:return Plan.model_validate_json(row[0])
def forget(q):
    with closing(connect()) as db,db:db.execute('delete from review where question=?',(key(q),))
def entries():
    if not DB.exists():return []
    with closing(connect()) as db:return db.execute('select question,note,plan is not null from review').fetchall()

def suggestion(q):
    """Near matches can be reviewed but must never silently change the calculation."""
    if not enabled.get() or not DB.exists():return None
    from semantic import embed
    with closing(connect()) as db:
        rows=db.execute('select question,plan from review where plan is not null order by rowid desc limit 80').fetchall()
    if not rows:return None
    vectors=embed([key(q)]+[r[0] for r in rows])
    similarity=vectors[1:]@vectors[0]
    i=int(similarity.argmax())
    return rows[i][0] if .84<float(similarity[i]) and rows[i][0]!=key(q) else None
