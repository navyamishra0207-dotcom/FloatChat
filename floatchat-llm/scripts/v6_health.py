"""Read-only release checks for local data, model assets and evidence. No network."""
from pathlib import Path
import sys,sqlite3,json,hashlib
from contextlib import closing
import pyarrow.parquet as pq
from v6_sources import ROOT,digest
def check(condition,message):
    if not condition:raise RuntimeError(message)

def run(deep=False):
    report=json.loads((ROOT/'reports/v6_manifest.json').read_text())
    assets={r['path']:r for r in report['assets']}
    for path,r in assets.items():
        p=ROOT/path
        check(p.is_file() and p.resolve().is_relative_to(ROOT),f'Missing or external asset: {path}')
        check(r.get('url','').startswith('https://'),f'Invalid source URL: {path}')
        if deep or path.startswith('knowledge_base/'):
            check(digest(p)==r['sha256'],f'Checksum mismatch: {path}')
    index=ROOT/'knowledge_index'
    with closing(sqlite3.connect((index/'search.db').as_uri()+'?mode=ro',uri=True)) as db:
        check(db.execute('pragma integrity_check').fetchone()==('ok',),'Index damage')
        rows=db.execute('select body,source,page,url,length(embedding) from docs left join vectors on docs.rowid=vectors.id order by docs.rowid')
        sources=set()
        with (index/'chunks.jsonl').open(encoding='utf8') as f:
            from itertools import zip_longest
            for n,(row,line) in enumerate(zip_longest(rows,f),1):
                check(row and line,'Index length mismatch')
                r=json.loads(line)
                source=r['source']
                sources.add(source)
                meta=assets['knowledge_base/'+source]
                check(r['sha256']==meta['sha256'],f'Stale source: {source}')
                check(row==(r['text'],source,r['page'],meta['url'],384*4),f'Index mismatch at {n}')
    check(len(sources)==sum(p.startswith('knowledge_base/') for p in assets),'Unindexed documents')
    for file in ['tokenizer.json','model_quantized.onnx']:
        check((ROOT/'models/MiniLM'/file).stat().st_size>1000,'Missing local embedding asset')
    sizes={}
    for folder in ['adjusted','historical']:
        path=ROOT/'Data/processed'/folder
        for table in ['prof_checked','Sprof_checked','prof_derived','Sprof_derived','diagnostics','ersst']+(['environment'] if folder=='adjusted' else []):
            size=pq.ParquetFile(path/(table+'.parquet')).metadata.num_rows
            check(size>0,f'Empty {table}')
            sizes[folder+'/'+table]=size
        check((path/'coverage.json').exists(),'Missing coverage inventory')
    for table in ('prof','Sprof'):
        check(not json.loads((ROOT/'Data/historical'/(table+'_build_errors.json')).read_text()),'Historical build failure')
    print(json.dumps(dict(assets=len(assets),documents=len(sources),chunks=n,rows=sizes,all_source_checksums=deep),indent=2))
if __name__=='__main__':run('--deep' in sys.argv)

