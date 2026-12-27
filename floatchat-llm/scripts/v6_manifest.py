"""Reconcile local sources, provenance, reuse terms and checksums."""
from v6_sources import ROOT,DATA,ENV,HIST,digest
from datetime import datetime,timezone
import json
from netCDF4 import Dataset
KB=ROOT/'knowledge_base'
def get(p):return json.loads(p.read_text(encoding='utf-8-sig')) if p.exists() else {}
def records():
    for folder in [ENV,HIST,DATA/'argo_qc']:
        for f in sorted(folder.glob('*.nc')):
            rec=get(f.with_suffix('.json' if folder.name=='argo_qc' else '.nc.json'))
            if folder==ENV:
                with Dataset(f) as d:
                    rec['netcdf_title']=getattr(d,'title','')
                    rec['units']={k:v.units for k,v in d.variables.items() if v.ndim==3 and hasattr(v,'units')}
                if f.stem=='rain':rec['version']='GPCP v2.3'
                if f.stem.startswith('sst'):rec['citation']='https://www.ncei.noaa.gov/products/optimum-interpolation-sst'
            else:
                rec.setdefault('accessed',rec.get('retrieved'))
                rec.update(citation='https://doi.org/10.17882/42182',terms='https://argo.ucsd.edu/data/acknowledging-argo/')
                rec.setdefault('version',rec.get('modified') or 'GDAC snapshot by digest')
                rec.setdefault('purpose','Regional Argo adjusted profiles')
            yield f,rec
    # Earlier builds did not log the retrieval time or which mirror responded.
    for name in ['ar_index_global_prof.txt.gz','argo_synthetic-profile_index.txt.gz']:
        yield DATA/'argo_qc'/name,dict(url='https://data-argo.ifremer.fr/'+name,accessed=None,
            version='Local snapshot by digest',citation='https://doi.org/10.17882/42182',
            purpose='Float selection. URL is canonical. Original download mirror unknown.',
            terms='https://argo.ucsd.edu/data/acknowledging-argo/')
    from fetch_sst import URL
    yield DATA/'processed/adjusted/ersst.parquet',dict(url=URL,accessed=None,version='ERSSTv5',
        purpose='2019–2025 derived regional subset. Digest covers the Parquet file.',
        citation='https://psl.noaa.gov/data/gridded/data.noaa.ersst.v5.html',terms='https://www.noaa.gov/disclaimer')
    info={}
    for name in ('sources','papers','manuals','notes_v6'):info.update(get(KB/(name+'.json')))
    for f in sorted(KB.rglob('*')):
        if f.suffix.lower() not in ('.txt','.pdf','.md') or f.name=='README.md':continue
        rec=info.get(f.relative_to(KB).as_posix(),{})
        if isinstance(rec,str):rec={'url':rec}
        rec.setdefault('terms',rec.get('license','Legacy source. Check rights before redistribution.'))
        rec.setdefault('version',rec.get('year','Local snapshot by digest'))
        rec.setdefault('accessed',rec.get('retrieved'))
        rec.setdefault('citation',rec.get('doi') or rec.get('url'))
        rec.setdefault('purpose','Scientific retrieval')
        yield f,rec
if __name__=='__main__':
    assets=[]
    for f,rec in records():
        sha=digest(f)
        assert sha==rec.get('sha256',sha),f
        assets.append(dict(rec,path=f.relative_to(ROOT).as_posix(),sha256=sha))
    report=dict(created=datetime.now(timezone.utc).isoformat(),assets=assets,
        missing_urls=[r['path'] for r in assets if not r.get('url')],
        missing_dates=sum(not r.get('accessed') for r in assets),
        rejected_candidates=get(DATA/'library_v6'/'failures.json'))
    (ROOT/'reports/v6_manifest.json').write_text(json.dumps(report,indent=2))
    print(len(assets),len(report['missing_urls']),report['missing_dates'],len(report['rejected_candidates']))

