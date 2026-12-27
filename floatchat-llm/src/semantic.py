"""Local sentence embeddings for the Xenova all-MiniLM-L6-v2 ONNX export."""
from functools import lru_cache
from pathlib import Path
import numpy as np

MODEL=Path(__file__).resolve().parents[1]/'models'/'MiniLM'

@lru_cache(maxsize=1)
def encoder():
    from tokenizers import Tokenizer
    import onnxruntime as ort
    tokenizer=Tokenizer.from_file(str(MODEL/'tokenizer.json'))
    tokenizer.enable_truncation(max_length=256)
    tokenizer.enable_padding()
    options=ort.SessionOptions()
    options.intra_op_num_threads=4
    session=ort.InferenceSession(str(MODEL/'model_quantized.onnx'),options,providers=['CPUExecutionProvider'])
    return tokenizer,session

def embed(batch):
    tokenizer,session=encoder()
    encoded=tokenizer.encode_batch(batch)
    ids=np.array([x.ids for x in encoded],dtype=np.int64)
    mask=np.array([x.attention_mask for x in encoded],dtype=np.int64)
    hidden=session.run(None,dict(input_ids=ids,attention_mask=mask,token_type_ids=np.zeros_like(ids)))[0]
    pooled=(hidden*mask[:,:,None].astype(np.float32)).sum(axis=1)
    return pooled/np.maximum(np.linalg.norm(pooled,axis=1,keepdims=True),1e-9)

def build_vectors(records,db,path):
    import sqlite3
    from contextlib import closing
    cached={}
    if path.exists():
        with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as old:
            if old.execute("SELECT 1 FROM sqlite_master WHERE name='vectors'").fetchone():
                cached=dict(old.execute('SELECT body,embedding FROM docs JOIN vectors ON docs.rowid=vectors.id'))
    db.execute('CREATE TABLE vectors (id INTEGER PRIMARY KEY, embedding BLOB)')
    for i in range(0,len(records),16):
        texts=[r['text'] for r in records[i:i+16]]
        missing=[t for t in texts if t not in cached]
        if missing:
            cached.update((t,v.tobytes()) for t,v in zip(missing,embed(missing)))
        db.executemany('INSERT INTO vectors VALUES (?,?)',[(i+j+1,cached[t]) for j,t in enumerate(texts)])
        if i%800==0: print(i,len(records),flush=True)

@lru_cache(maxsize=2)
def matrix(path,stamp):
    import sqlite3
    from contextlib import closing
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as db:
        return np.frombuffer(b''.join(v for v, in db.execute('SELECT embedding FROM vectors ORDER BY id')),dtype=np.float32).reshape(-1,384)
