"""Source-level recall on preselected references, plus elapsed time and unrelated prompts."""
import os,time,json,statistics
from pathlib import Path
from rag import retrieve
# A named reference is one acceptable positive. Other relevant studies can rank ahead of it.
queries=[
('How is heat redistributed by the monsoon in the upper ocean?','Monsoon-upper-ocean-heat-budget'),
('Why are floats recalibrated with other instruments?','Argo-sensor-reference-checks'),
('What prevents turbulence from reaching colder layers in the Bay?','Bay-of-Bengal-stratification'),
('Why is a vector average affected by changing direction?','Wind-vector-and-scalar'),
('How does water enter the Bay of Bengal oxygen minimum zone?','Ventilation-of-the-Bay'),
('What is the influence of eddy transport on Arabian Sea oxygen sinks?','Controlling-factors-of-the-oxygen'),
('How does stratification drive Arabian Sea deoxygenation?','Arabian-Sea-stratification-and-deoxygenation'),
('Which corrections are used for oxygen nitrate and pH in delayed mode?','Delayed-Mode-Quality-Control-of-Oxygen'),
('What is the extent of the Argo dataset between 1999 and 2019?','Argo-Data-1999-2019'),
('What is the effect of different seasons on barrier layers?','Seasonal-and-interannual-variabilities-of-the-barrie'),
('How do salinity gradients affect biological productivity?','Salinity-stratification-controlled'),
('Can reef forming organisms withstand ocean acidification?','Carbonate-shells'),
('How does reduced atmospheric exchange affect coastal hypoxia?','Coastal-hypoxia'),
('What is the seasonal climatology used in marine heatwaves?','Marine-heatwaves'),
('Does temperature influence the solubility of atmospheric gases?','NOAA-gas-solubility'),
('How does marine heat fuel a cyclone?','Tropical-cyclone-heat-transfer'),
('Oceanographic measurements using millions of Argo profiles','Argo-Data-1999-2019'),
('Argo floats estimating velocity from trajectories','Scripps-Argo-Trajectory'),
('What causes a chlorophyll fluorescence sensor to underestimate during daylight?','Chlorophyll-fluorescence-quenching'),
('Where can I get daily sea surface temperature analysis?','OISST-analysis')]
def main():
    report={}
    for mode in ['0','1']:
        os.environ['FLOATCHAT_WINDOWS']=mode
        from retrieval_v8 import load
        from rag import INDEX
        if mode=='1':load(INDEX,INDEX.stat().st_mtime_ns,INDEX.with_name('v8_windows.db').stat().st_mtime_ns)
        retrieve('ocean circulation retrieval warmup',limit=10,scientific=True)
        rows=[]
        for q,label in queries:
            start=time.perf_counter()
            hits=retrieve(q,limit=10,scientific=True)
            sources=[h['source'] for h in hits]
            pos=next((n for n,s in enumerate(sources,1) if label.lower() in s.lower()),None)
            rows.append(dict(q=q,label=label,rank=pos,elapsed=time.perf_counter()-start,sources=sources))
        summary=dict(at5=sum(0<(r['rank'] or 99)<=5 for r in rows),at10=sum(bool(r['rank']) for r in rows),median_seconds=statistics.median(r['elapsed'] for r in rows))
        print(mode,summary)
        report[mode]=dict(summary=summary,rows=rows,unrelated_pool_counts=[len(retrieve(q,limit=10,scientific=True)) for q in ['violin tuning pegs','lunar craters','knitting yarn']])
    Path('reports/V8_search.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':main()
