"""Generate once before changing the engine. Never overwrite the frozen inputs."""
import json,hashlib,calendar,random
from pathlib import Path
rng=random.Random(847113)
seas=['Arabian Sea','Bay of Bengal']
fields={'temperature':'temperature','salinity':'salinity','doxy':'oxygen','nitrate':'nitrate','ph':'pH','chlorophyll':'chlorophyll','bbp700':'backscatter'}
def build(hold):
    chats=[]
    def add(cat,q,**expect):chats.append([dict(category=cat,q=q,expect=expect)])
    for i in range(15 if hold else 30):
        v=list(fields)[i%7]
        region=rng.choice(seas)
        z=rng.randint(15,400)
        stat=rng.choice(['mean','median'])
        unit=rng.choice(['m','dbar'])
        add('numeric',f'{stat.title()} {fields[v]} in {region} at {z} {unit}',v=v,z=z,stat=stat,unit=unit,region=region)
    if hold:
        for concept in ['salinity compensation and density gradients','upwelling and carbon dioxide release','summer cloud cover and surface heating','mixing and nutrient limitation','lateral advection and oxygen transport','fluorescence quenching and sensor depth','monsoon reversals and western boundary currents','heat storage and cyclone intensification','winter evaporation and convection','freshening and cyclone cooling','daylight and apparent chlorophyll loss','respiration and carbon export','density stratification and internal waves','surface heat loss and entrainment','dissolved oxygen and metabolic stress']:
            add('science','How are '+concept+' connected in the ocean?')
        for i in range(5):
            v=list(fields)[i]
            chats.append([dict(category='conversation',q=q,expect={}) for q in [f'Compare {fields[v]} in both seas at {i*60+31} m','And in November 2022?',f'Now at {i*45+17} m','Plot those results']])
        return chats
    for concept in ['freshwater input and mixing in the Bay of Bengal','microbial respiration and ventilation in oxygen minimum zones','monsoon winds and upwelling off Oman','thermocline depth and cyclone cooling','nitrate availability and light limitation','CO2 uptake and seawater pH','freshening and the barrier layer','temperature and oxygen solubility','salinity and seawater density','the Indian Ocean Dipole and upwelling','wind stress and Ekman transport','phytoplankton and oxygen loss at depth','heat flux and winter convection','oxygen loss and denitrification','solar heating and stratification','eddy stirring and nutrient transport','calibration drift and salinity trends','turbulence and entrainment','chlorophyll fluorescence and daylight','carbonate chemistry and shell formation','rainfall and sea surface salinity','marine heatwaves and coral stress','thermal expansion and sea level','river plumes and coastal productivity','seasonal circulation and oxygen supply','evaporation and latent heat loss','sensor response and profile resolution','sampling depth and oxygen correlations','biological production and carbon export','wind mixing and subsurface temperature inversions']:
        add('science','Explain the relationship between '+concept+'. What limits this explanation?')
    for x in ['a halocline','a Rossby wave','a pycnocline','isopycnal mixing','the Somali Current','a Wyrtki jet','seawater alkalinity','a temperature inversion','particle backscatter','an oxygen saturation anomaly','a CTD sensor','the biological pump','ocean ventilation','a marine heatwave','a conductivity cell','a thermocline','a deep chlorophyll maximum','a density compensated layer','a profiling cycle','a coastal upwelling zone']:
        add('concept','What is '+x+'?')
    for i in range(20):
        v,mechanism=[('temperature','mixing'),('salinity','freshwater'),('oxygen','ventilation'),('nitrate','biological uptake'),('chlorophyll','light availability')][i%5]
        add('mixed',f'Compare {v} in both seas at {18+i*13} m and explain how {mechanism} could affect the contrast.')
    for i in range(15):
        typo=['temprature','salinty','dissolve oxygen','nitrte','chlorophyl'][i%5]
        add('typo',f'Mean {typo} in {seas[i%2]} at {31+i*31} meteres',v=list(fields.values())[0] if i%5==0 else ['temperature','salinity','doxy','nitrate','chlorophyll'][i%5])
    for q in ['Compare it','And at 120?','What was higher?','Graph that','Same sea as before','What about the previous month?','Compare both','How much at depth?','What was the difference?','Show the other one']:
        add('ambiguous',q)
    for q in ['Does salinity alone determine density?','Is higher chlorophyll always more biomass?','Is a decibar always one metre?','Does a shallow mixed layer prove a barrier layer?','Can correlation prove causality?','Is every negative nitrate estimate bad?','Does an Argo QC flag guarantee accuracy?','Does warming always increase oxygen solubility?','Does every bloom cause hypoxia?','Do all floats measure pH?']:
        add('premise',q)
    for q in ['Forecast oxygen in 2040','Mean salinity in the Baltic Sea','Mean water temperature at 8000 m','Show phosphate at 120 m','Mean nitrate in the Atlantic Ocean','Mean salinity in 1890','Compare silicate in both seas at 55 m','Mean temperature on Mars at 60 m','Show fish abundance at 90 m','Compare oxygen in the Red Sea at 35 m']:
        add('unsupported',q)
    for q in ['Correlation between temperature and oxygen in the Arabian Sea','Annual trend of salinity at 123 m in Bay of Bengal from 2010 to 2023','Compare oxygen by year in both seas at 110 m','Mean nitrate in Arabian Sea at 99 m with equal weight per float','Correlation between temperature and salinity in Bay of Bengal at 300 m']:
        add('statistics',q)
    for i in range(25):
        v=fields[list(fields)[i%7]]
        turns=[('conversation',f'Compare {v} in both seas at {35+11*i} m')]
        if i<10:turns.append(('graph','Show the graph'))
        if i<2:turns.extend(('followup',q) for q in ['Use equal weight per float','Now at 137 m','And in 2021?','Now in July','What about 2022?','And in March?','Now at 74 m','Use equal weight per profile','How many floats contributed?'])
        if 2<=i<24:turns.append(('followup',f'Now at {43+i*17} m'))
        chats.append([dict(category=k,q=q,expect={}) for k,q in turns])
    return chats
for hold,name in [(True,'holdout'),(False,'dev')]:
    chats=build(hold)
    p=Path('tests/fixtures/v10_'+name+'.json')
    with p.open('x',encoding='utf8') as f:json.dump(chats,f,indent=2)
    print(name,sum(map(len,chats)),hashlib.sha256(p.read_bytes()).hexdigest())
