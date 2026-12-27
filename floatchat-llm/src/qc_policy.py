"""Per-session screening policy. The original datasets remain available for replication."""
from contextvars import ContextVar
from pathlib import Path
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]/'Data'/'processed'
OFFICIAL=ROOT/'official'
official=ContextVar('official',default=False)
def available():
    for name in ('incois_clean','doxy_clean','master_argo'):
        raw=ROOT/f'{name}.parquet'
        enriched=OFFICIAL/raw.name
        if not raw.is_file() or not enriched.is_file() or enriched.stat().st_mtime_ns<raw.stat().st_mtime_ns:
            return False
    return True

def read(source,cols,filters,variables):
    directory=OFFICIAL if official.get() else ROOT
    flags=[]
    if official.get():
        flags=['pressure_qc','position_qc','time_qc']
        if source=='master_argo':
            flags+=['doxy_pressure_qc','doxy_position_qc','doxy_time_qc']
        flags+=[v+'_qc' for v in sorted(variables) if v in ('temperature','salinity','doxy')]
    return pd.read_parquet(directory/f'{source}.parquet',columns=list(dict.fromkeys(cols+flags)),filters=filters or None)

def missing(df):
    return df.filter(regex='_qc$').lt(0).any(axis=1)

def rejected(df):
    flags=df.filter(regex='_qc$')
    if flags.empty and not len(flags.columns):raise ValueError('Missing official QC columns')
    return flags.ne(1).any(axis=1)


def revision():
    """Identify the active screening rules and input snapshot for session results."""
    directory=OFFICIAL if official.get() else ROOT
    inputs=[directory/(n+'.parquet') for n in ('incois_clean','doxy_clean','master_argo')]
    if adjusted.get():
        inputs=[ROOT/'adjusted'/(n+'_checked.parquet') for n in ('prof','Sprof')]
        inputs.extend(ROOT/'adjusted'/n for n in ['prof_derived.parquet','Sprof_derived.parquet','diagnostics.parquet','ersst.parquet','coverage.json'])
        inputs.extend([ROOT/'adjusted'/'environment.parquet',ROOT/'historical'/'coverage.json'])
        inputs.extend([ROOT.parent/'v8_inventory'/n for n in ['manifest.json','bgc2026.parquet']])
        inputs.extend(ROOT.parent/'v9_core'/n for n in ('manifest.json','core2026.parquet'))
        inputs.extend(ROOT.parent.parent/'knowledge_base'/'v10'/n for n in ('passages.json','vectors.npy','findings.json','concepts.json'))
        inputs.extend(sorted((ROOT.parent.parent/'src').glob('*v10.py')))
        inputs.extend(sorted((ROOT.parent.parent/'src').glob('*v9.py')))
        inputs.extend(sorted((ROOT.parent.parent/'src').glob('*v11.py')))
        inputs.append(ROOT.parent.parent/'knowledge_base'/'v11_glossary.json')
        inputs.extend(sorted((ROOT/'historical').glob('*.parquet')))
        inputs.extend(ROOT.parent.parent/("src" if n.endswith(".py") else "")/n for n in ('knowledge_base/v9_paper_facets.json','knowledge_base/v9_methods.json','sampling_v8.py','dialogue_v8.py','retrieval_v8.py','sampling_review.py','evidence_coverage.py','response_plan.py','response_writer.py','evidence_plan.py','science_language.py','analytics.py','assistant_engine.py','adjusted_ui.py','gemini_pacing.py','semantic.py','planner.py','regional_language.py','regional_science.py','knowledge_base/regional_mechanisms.json','range_parser.py','research.py','mechanism_check.py','rag.py','knowledge_index/search.db','memory_store.py','interpret.py'))
    inputs.extend(ROOT.parent.parent/("src" if n.endswith(".py") else "")/n for n in ('query_engine.py','inverse_analysis.py','qc_policy.py','llm_engine.py'))
    return (adjusted.get(),local_checks.get(),official.get(),tuple((p.stat().st_mtime_ns,p.stat().st_size) if p.exists() else None for p in inputs))
adjusted=ContextVar('adjusted',default=False)
local_checks=ContextVar('local_checks',default=True)
def adjusted_ready():
    folder=ROOT/'adjusted'
    for k in ('prof','Sprof'):
        src=folder/(k+'.parquet')
        dest=folder/(k+'_checked.parquet')
        if src.exists() and (not dest.exists() or dest.stat().st_mtime_ns<src.stat().st_mtime_ns):return False
    return all((ROOT/'adjusted'/n).exists() for n in ['prof_checked.parquet','Sprof_checked.parquet','coverage.json'])
