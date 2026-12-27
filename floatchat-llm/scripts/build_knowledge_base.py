"""Local PDF/text ingestion, page provenance, deterministic chunks; local MiniLM embeddings."""
import hashlib,json,re,unicodedata
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
KB=ROOT/'knowledge_base'

def chunks(text,size=180,overlap=35):
    if not 0<=overlap<size: raise ValueError('Invalid overlap')
    text=unicodedata.normalize('NFKC',text)
    text=re.sub(r'(?<=[a-z])-\s*\n\s*(?=[a-z])','',text)
    words=text.split()
    for start in range(0,len(words),size-overlap):
        yield ' '.join(words[start:start+size])
        if start+size>=len(words): break

def build():
    import pymupdf as fitz
    file=KB/'transcripts.json'
    transcripts=json.loads(file.read_text()) if file.exists() else {}
    records=[]; errors=[]; docs=0
    for path in sorted(KB.rglob('*')):
        if not path.is_file() or path.suffix.lower() not in ('.pdf','.txt','.md') or path.name=='README.md': continue
        source=path.relative_to(KB).as_posix()
        try:
            digest=hashlib.sha256(path.read_bytes()).hexdigest()
            if path.suffix.lower()=='.pdf':
                with fitz.open(path) as doc: pages=[(i+1,p.get_text(sort=False)) for i,p in enumerate(doc)]
            else: pages=[(None,path.read_text(encoding='utf-8-sig'))]
            docs+=1
            for page,text in pages:
                if not text.strip():
                    text=transcripts.get(digest,{}).get(str(page),'')
                if not text.strip(): errors.append({'source':source,'page':page,'error':'No extractable text; OCR not performed'}); continue
                for i,chunk in enumerate(chunks(text)):
                    cid=hashlib.sha256(f'{source}:{digest}:{page}:{i}'.encode()).hexdigest()
                    records.append(dict(id=cid,source=source,sha256=digest,page=page,chunk_index=i,text=chunk))
        except Exception as e: errors.append({'source':source,'error':str(e)})
    out=ROOT/'knowledge_index'; out.mkdir(exist_ok=True)
    tmp=out/'chunks.jsonl.tmp'
    with tmp.open('w',encoding='utf-8') as f:
        for r in records: f.write(json.dumps(r,ensure_ascii=False)+'\n')
    if not records: raise SystemExit('No readable documents. Previous index retained.')
    from rag import index_records
    register=KB/'sources.json'
    urls=json.loads(register.read_text()) if register.exists() else {}
    for file in ['papers.json','manuals.json']:
        if (KB/file).exists():
            for name,info in json.loads((KB/file).read_text()).items():
                urls[name]=info if isinstance(info,str) else info['url']
    index_records(records,urls)
    tmp.replace(out/'chunks.jsonl')
    report=dict(documents=docs,chunks=len(records),errors=errors)
    (out/'ingestion_report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))
    if not records: raise SystemExit('No chunks produced. Add readable scientific documents first.')
if __name__=='__main__': build()
