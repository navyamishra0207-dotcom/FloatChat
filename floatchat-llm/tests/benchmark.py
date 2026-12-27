"""Reproducible document hit-rate benchmark. No external calls."""
import json
from pathlib import Path
from rag import retrieve

# Gold source fragments, each followed by four questions about the source topic.
TOPICS = """
how-do-floats-work|How does a profiling float dive?|How is buoyancy controlled by pumping oil?|What inflates the external bladder?|How does an Argo instrument return to the surface?
about.txt,faq.txt|What is Argo?|What does the international float program measure?|Why deploy drifting robotic instruments?|What is the purpose of Argo?
how-to-use-argo-files,data-faq|How do I use adjusted Argo data?|What does DATA_MODE mean?|How should I select PSAL_ADJUSTED?|Which QC flags identify good observations?
data-faq,faq.txt|How do I access Argo data?|What is a GDAC?|Where are Argo files stored?|How frequently are float data distributed?
BOA_Argo|What is BOA Argo?|How is BOA_Argo gridded?|Which depth levels are in BOA Argo?|What is the resolution of the BOA dataset?
Incois|What is INCOIS objective analysis?|How does INCOIS grid Argo profiles?|Which analysis method does INCOIS use?|What fields does the INCOIS gridded product provide?
Effects-of-Freshwater,Adrift-Upon,Air-Sea-Interaction|Why does freshwater cause stratification in the Bay of Bengal?|How does river runoff affect Bay of Bengal nutrients?|How does a buoyant surface layer influence mixing in the Bay of Bengal?|How does freshwater influence Bay of Bengal phytoplankton?
Monsoon-Mixing,Adrift-Upon|When is turbulent mixing strongest in the Bay of Bengal?|How does monsoon mixing vary seasonally in the Bay of Bengal?|How does subsurface turbulence change during a monsoon?|What do year-long turbulence observations reveal in the Bay of Bengal?
Air-Sea-Interaction,os-17|How does the Bay of Bengal interact with the atmosphere?|What determines air sea heat fluxes over the Bay of Bengal?|How do surface fluxes influence the Indian monsoon?|How does ocean coupling influence rainfall over the Bay of Bengal?
Ventilation-of-the-Bay|How is the Bay of Bengal oxygen minimum zone ventilated?|Does the southwest monsoon current transport oxygen?|How does oxygen reach the Bay of Bengal OMZ?|Which currents ventilate oxygen-poor waters in the Bay of Bengal?
Arabian-Sea-stratification,Shrinking-of,Differences-in-recent,Contrasting-evolution|How is the Arabian Sea losing oxygen?|How does global warming affect the Arabian Sea OMZ?|Does the Arabian Sea oxygen minimum zone shrink under climate change?|What drives future Arabian Sea deoxygenation?
Variations-in-Denitrification|What controls denitrification in the Arabian Sea?|How do Arabian Sea sediments reveal ventilation history?|What does nitrogen isotope variability tell us about the Arabian Sea?|When did denitrification change in the Arabian Sea?
Seasonal-variability,os-17|How does intermediate circulation vary in the Arabian Sea?|Where does Persian Gulf water spread?|How do monsoons influence Arabian Sea currents?|What is the seasonal cycle of Arabian Sea intermediate water?
Delayed-Mode-Quality|How is BGC Argo oxygen calibrated?|What is delayed mode QC for nitrate?|How are pH sensors corrected on floats?|How do in-air oxygen measurements help calibration?
BGC-Argo-v1,Two-databases|What is the BGC Argo plus dataset?|What variables are included in BGC-Argo+?|How are biogeochemical profiles compiled into databases?|Which BGC Argo products support marine ecosystem analysis?
Hyperspectral|What is hyperspectral radiometry on floats?|How do Argo floats measure underwater light spectra?|What is hyperspectral irradiance?|What is the role of radiometers on BGC floats?
Global-dataset-of-thermohaline|What are thermohaline staircases?|How do floats detect double diffusion?|How are staircase interfaces detected?|What characterises staircase mixed layers?
Scripps-Argo|What is the Scripps trajectory based velocity product?|How are parking depth velocities estimated?|How is deep ocean velocity inferred from displacements?|What is the Argo trajectory velocity dataset?
An-Intrathermocline,Interactions-Between|Can an eddy affect a tropical cyclone in the Bay of Bengal?|How do marine heatwaves interact with cyclones?|How do cyclones cool the Bay of Bengal?|What is the role of intrathermocline eddies in storms?
Impact-of-a-Narrow|What is the Bay of Bengal coastal SST front?|How do narrow coastal fronts influence rainfall?|How do sea surface temperature gradients affect coastal winds?|What is the impact of a narrow coastal temperature front?
Modification-of-Upper,Monsoon-Mixing|How does subsurface mixing alter upper ocean temperature?|What changes the temperature structure below the surface of the Bay of Bengal?|How does subsurface heat flux influence temperature in the Bay of Bengal?|How does mixing redistribute heat beneath the surface?
Increased-mixed-layer|How does salinity change during monsoon intraseasonal oscillations?|Why does mixed layer salinity increase during active monsoon phases?|What causes intraseasonal salinity anomalies in the Bay of Bengal?|How do MISO events change sea surface salinity?
Bay-of-Bengal-2013|What happened during the 2013 northeast monsoon in the Bay of Bengal?|What currents were observed in the Bay of Bengal in 2013?|What did the 2013 northeast monsoon cruise measure?|How does the northeast monsoon affect upper ocean circulation?
Argo-Data-1999,The-Argo-Program,Argo-The-Global|How did the global profiling array develop?|How many profiles were collected by 2019?|What are the goals of Deep Argo?|How does Argo contribute to global ocean observing?
os-17|How does the Indian Ocean Dipole affect circulation?|What is the Indonesian Throughflow?|What are Wyrtki jets?|How does the Agulhas Current transport heat?
"""
def evaluate():
    results=[]
    for row in TOPICS.strip().splitlines():
        gold,*questions=row.split('|')
        for question in questions:
            scores={}
            for method in ('bm25','hybrid'):
                hits=retrieve(question,hybrid=method=='hybrid')
                scores[method]=next((i for i,h in enumerate(hits,1) if any(k in h['source'] for k in gold.split(','))),0)
            results.append(dict(question=question,expected=gold,**scores))
    metrics={m:dict(hit_at_5=sum(bool(r[m]) for r in results)/len(results),
                    mrr_at_5=round(sum(1/r[m] for r in results if r[m])/len(results),4))
             for m in ('bm25','hybrid')}
    print(len(results),metrics)
    Path('reports/benchmark_results.json').write_text(json.dumps(dict(metrics=metrics,results=results),indent=2))
if __name__=='__main__':evaluate()
