"""Audit all token windows and their provenance, independently of retrieval scoring."""
from contextlib import closing
from pathlib import Path
from tokenizers import Tokenizer
from rag import INDEX
from semantic import MODEL
import hashlib,json,sqlite3
def main():
    tok=Tokenizer.from_file(str(MODEL/'tokenizer.json'))
    tok.no_padding();tok.no_truncation()
    stats=dict(parents=0,windows=0,max_tokens=0)
    dbpath=INDEX.with_name('v8_windows.db')
    with closing(sqlite3.connect(dbpath.as_uri()+'?mode=ro',uri=True)) as db,closing(sqlite3.connect(INDEX.as_uri()+'?mode=ro',uri=True)) as parent:
        assert db.execute('select version from meta').fetchone()[0]==hashlib.sha256(INDEX.read_bytes()).hexdigest()
        for i,body in parent.execute('select rowid,body from docs order by rowid'):
            digest=hashlib.sha256(body.encode()).hexdigest()
            end=0
            for a,b,h,n in db.execute('select start,stop,hash,length(vector) from child where parent=? order by start',(i,)):
                assert h==digest and n==384*4 and not tok.encode(body[end:a],add_special_tokens=False).ids,(i,a,b)
                tokens=len(tok.encode(body[a:b]).ids)
                assert 2<tokens<=256
                stats['max_tokens']=max(tokens,stats['max_tokens'])
                stats['windows']+=1
                end=b
            assert not tok.encode(body[end:],add_special_tokens=False).ids,i
            stats['parents']+=1
    print(stats)
    Path('reports/V8_window_check.json').write_text(json.dumps(stats,indent=2))
if __name__=='__main__':main()
