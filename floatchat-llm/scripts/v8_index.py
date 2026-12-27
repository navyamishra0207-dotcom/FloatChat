"""Build parallel sentence windows with exact offsets into the original indexed passages."""
import sqlite3, hashlib, re
from contextlib import closing
from tokenizers import Tokenizer
from rag import INDEX
from semantic import MODEL,embed
import numpy as np

def windows(body,tok):
    encoded=tok.encode(body,add_special_tokens=False)
    offsets=encoded.offsets
    i=0
    while i<len(offsets):
        j=min(i+242,len(offsets))
        if j<len(offsets):
            j=next((k for k in range(j,i+140,-1) if body[offsets[k-1][1]-1] in '.!?'),j)
        while j>i:
            start,end=offsets[i][0],offsets[j-1][1]
            if len(tok.encode(body[start:end]).ids)<=256:break
            j-=1
        if j<=i:raise ValueError('No usable boundary')
        yield start,end,body[start:end]
        if j==len(offsets):break
        i=max(i+1,j-30)

def main():
    tok=Tokenizer.from_file(str(MODEL/'tokenizer.json'))
    tok.no_truncation();tok.no_padding()
    path=INDEX.with_name('v8_windows.db')
    with closing(sqlite3.connect(INDEX.as_uri()+'?mode=ro',uri=True)) as db,closing(sqlite3.connect(path)) as out:
        out.execute('create table if not exists child(parent integer, start integer, stop integer, hash text, vector blob, primary key(parent,start))')
        out.execute('create table if not exists meta(version text)')
        version=hashlib.sha256(INDEX.read_bytes()).hexdigest()
        if out.execute('select version from meta').fetchone() not in [None,(version,)]:raise ValueError('Index changed')
        out.execute('insert or ignore into meta(rowid,version) values (1,?)',(version,))
        out.commit()
        done=out.execute('select coalesce(max(parent),0) from child').fetchone()[0]
        batch=[]
        def flush():
            vectors=embed([x[-1] for x in batch])
            out.executemany('insert into child values (?,?,?,?,?)',[(p,a,b,h,v.astype(np.float32).tobytes()) for (p,a,b,h,_),v in zip(batch,vectors)])
            out.commit()
            batch.clear()
        for key,body in db.execute('select rowid,body from docs where rowid>? order by rowid',(done,)):
            digest=hashlib.sha256(body.encode()).hexdigest()
            batch.extend((key,a,b,digest,t) for a,b,t in windows(body,tok))
            if len(batch)>=24:flush()
            if key%500==0:print(key,flush=True)
        if batch:flush()
        print(out.execute('select count(*),count(distinct parent) from child').fetchone())
if __name__=='__main__':main()
