"""Read-only catalog and coverage audit, including physical document and index checks."""
from pathlib import Path
import json,hashlib,sqlite3,re,collections
import pymupdf
import pyarrow.parquet as pq
def digest(f):
    with f.open('rb') as handle:return hashlib.file_digest(handle,'sha256').hexdigest()
def write(name,obj):
    Path('reports/V10_'+name+'.json').write_text(json.dumps(obj,indent=2,ensure_ascii=False),encoding='utf8')
def main():
    root=Path('knowledge_base')
    db=sqlite3.connect('file:knowledge_index/search.db?mode=ro',uri=True)
    papers=json.loads((root/'papers.json').read_text(encoding='utf-8-sig'))
    passages=collections.defaultdict(list)
    for s,b,p,u in db.execute('select source,body,page,url from docs'):passages[s].append((b,p,u))
    for h in json.loads((root/'v10/passages.json').read_text(encoding='utf8')):
        passages[h['source']].append((h['text'],None,h['url']))
        papers[h['source']]=h
    for path in ['v10/concepts.json','v9_methods.json']:
        for title,u,body,*_ in json.loads((root/path).read_text(encoding='utf-8-sig')):
            s=path+'#'+title
            passages[s].append((body,None,u))
            papers[s]={'title':title}
    for f in root.rglob('*'):
        if f.suffix in ('.pdf','.txt','.html'):passages[f.relative_to(root).as_posix()]
    subjects={'foundations':'seawater|oceanography','physics':'stratification|entrainment|upwelling|mixing','chemistry':'alkalinity|salinity|acidification','biology':'phytoplankton|zooplankton|biomass','biogeochemistry':'respiration|nitrate|oxygen minimum|remineralization','Indian Ocean':'monsoon|Indian Ocean|Arabian Sea|Bay of Bengal','air-sea':'evaporation|surface flux|wind stress','climate':'warming|climate|ENSO|dipole','measurement':'sensor|calibration|quality control','statistics':'regression|confidence interval|sampling bias|correlation','Argo':'Argo','advanced research':'simulation|modelling|coupled model|isopycnal'}
    rows=[]
    hashes={}
    for name,parts in sorted(passages.items()):
        m=papers.get(name,{})
        f=root/name.split('#')[0]
        pages=None
        warnings=[]
        if not f.exists():warnings.append('source absent')
        if not parts:warnings.append('not indexed')
        if f.suffix=='.pdf' and f.is_file():
            try:
                with pymupdf.open(f) as pdf:
                    pages=len(pdf)
                    if pdf.needs_pass or not pages:warnings.append('encrypted or empty')
                    if any(p and not 1<=p<=pages for b,p,u in parts):warnings.append('page out of bounds')
                    if len({p for _,p,_ in parts})<pages*.6:warnings.append('limited indexed page coverage')
            except Exception:warnings.append('cannot open')
        body=' '.join(b for b,_,_ in parts)
        if body.count('�')>3:warnings.append('replacement characters')
        if f.is_file() and f not in hashes:hashes[f]=digest(f)
        regions=[k for k in ['Arabian Sea','Bay of Bengal','Indian Ocean'] if k.lower() in body.lower()]
        rows.append(dict(file=name,sha256=hashes.get(f),title=m.get('title') or f.stem,authors=m.get('authors') or m.get('author'),year=m.get('year'),publisher=m.get('journal'),url=m.get('url') or (parts[0][2] if parts else None),doi=m.get('doi'),access=m.get('accessed'),license=m.get('license') or 'Unknown. Check original before redistribution.',purpose='reference summary' if '#' in name or '-summary' in name else 'scientific retrieval',pages=pages,indexed_passages=len(parts),issues=warnings,regions=regions,coverage=[k for k,v in subjects.items() if re.search(v,body,re.I)]))
    write('DOCUMENT_MANIFEST',rows)
    products=[]
    for folder in ['processed/adjusted','historical','v8_inventory','v9_core']:
        for f in Path('Data',folder).glob('*.parquet'):
            meta=pq.ParquetFile(f)
            products.append(dict(path=f.as_posix(),sha256=digest(f),rows=meta.metadata.num_rows,columns=meta.schema.names,manifest=[x.as_posix() for x in f.parent.glob('*.json') if x.name in ['manifest.json','coverage.json','prof.json','Sprof.json']]))
    write('DATASET_MANIFEST',products)
    info=['# Knowledge audit','',f"{len(hashes)} distinct local files checked, including {sum(f.suffix=='.pdf' for f in hashes)} PDFs. {len(rows)} catalog entries include separately addressable notes. {len(hashes)-len(set(hashes.values()))} duplicate file hashes.",'',
    f"{sum(not x['indexed_passages'] for x in rows)} entries without passages. {sum(not x['url'] for x in rows)} missing URLs. {sum(not x['doi'] for x in rows)} without DOI metadata. This includes technical pages and notes where a DOI may not apply.",'','## Coverage by keyword','','| Subject | Matching entries |','|---|---:|']
    for k in subjects:info.append(f"| {k} | {sum(k in x['coverage'] for x in rows)} |")
    info+=['','Keyword presence measures discovery potential only. Limited page coverage may reflect figures or references. Tables, equations, scanned text and page boundaries still need manual inspection. Missing dates or licences are recorded as unknown. The primary index is preserved.','',str(dict(collections.Counter(i for r in rows for i in r['issues'])))]
    Path('reports/V10_KNOWLEDGE_AUDIT.md').write_text('\n'.join(info),encoding='utf8')
    print(info[2],info[-1])
if __name__=='__main__':main()
