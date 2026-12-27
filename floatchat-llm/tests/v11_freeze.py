"""Author once before implementation. Files are exclusive-create."""
import json,hashlib,random
from pathlib import Path
from collections import Counter
rng=random.Random(113039)
seas=['Arabian Sea','Bay of Bengal']
vs=['temperature','salinity','dissolved oxygen','nitrate','chlorophyll','pH','backscatter']
keys=['temperature','salinity','doxy','nitrate','chlorophyll','ph','bbp700']
def freeze(group,chats):
    p=Path('tests/fixtures/v11_'+group+'.json')
    with p.open('x',encoding='utf8') as f:json.dump(chats,f,indent=1)
    print(group,hashlib.sha256(p.read_bytes()).hexdigest(),len(chats),Counter(r['category'] for c in chats for r in c))
def row(c,q,**kw):return dict(category=c,q=q,expect=kw)
def add(*args,**kw):chats.append([row(*args,**kw)])
def numeric(n):
    for i in range(n):
        j=i%7
        z=rng.randrange(22,1950)
        stat=rng.choice(['mean','median'])
        region=rng.choice(seas)
        unit=rng.choice(['m','dbar'])
        var=vs[j]
        text=rng.choice(['{stat} {var} in the {region} at {z} {unit}','At {z} {unit}, what is the {stat} {var} in the {region}?','Find the {stat} {var} at {z} {unit} for the {region}','{region}, {z} {unit} — {stat} {var}?'])
        add('numeric',text.format(**locals()),v=keys[j],z=z,unit=unit,region=region,stat=stat)
chats=[]
numeric(30)
for a in 'wind curl and Ekman pumping|fresh lenses and salinity fronts|particle sinking and remineralization depth|alkalinity and buffering|baroclinic waves and thermocline displacement|sensor drift and interannual trends|nutrient entrainment and sunlight|air sea exchange and gas saturation|typhoon wakes and heat storage|oxygen demand and sinking speed|nitrate depletion and new production|subduction and ventilation|acidity and carbonate saturation|remote forcing and coastal sea level|winter cooling and convection|surface flux and sea breezes|tidal mixing and internal waves|aerosols and ocean colour|monsoon reversals and eddies|profile spacing and aliased variability'.split('|'):
    add('science','What links '+a+'? Give one reason the relationship might break down.')
for i in range(10):
    v=vs[i%7]
    chats.append([row('comparison',f'Contrast {v} between the two seas at {110+i*33} metres'),row('followup','Repeat at '+str(91+i*32)+' dbar'),row('followup','Restrict this to '+str(2010+i)),row('graph','Graph this comparison please')])
for q in ['Does sunlight alone control phytoplankton?','Can a single float represent an entire basin?','How would an optode bias change apparent oxygen utilization?','Can you forecast salinity in 2063?','Mean temperature in the Bering Sea at 55 m','Is an isothermal layer necessarily well mixed?','Show phosphate in both basins at 63 m','Is zero nitrate guaranteed by a missing record?','How might a changing float network mimic a trend?','Why is equal spacing in pressure different from spacing in depth?']:add('challenge',q)
freeze('holdout',chats)
chats=[]
for a in 'a nitracline|a thermocline|a halocline|a pycnocline|an isopycnal|a barrier layer|a mixed layer|a Wyrtki jet|a Rossby wave|the biological carbon pump|oxygen saturation|apparent oxygen utilization|practical salinity|Conservative Temperature|a CTD sensor|an Argo profile|a temperature inversion|a deep chlorophyll maximum|ocean ventilation|a marine heatwave|a density anomaly|the Arabian Sea OMZ|the Indian Ocean Dipole|a salinity front|seawater alkalinity|a profiling cycle|particle backscatter|Ekman transport|coastal upwelling|a nitrate sensor|oxygen solubility|a pressure reversal|ocean heat content|mesoscale stirring|a water mass'.split('|'):
    add('concept',rng.choice(['What is ','In plain English, what is ','Could you define ','What do scientists mean by '])+a+'?')
for a in '''Why can two warm seas store different amounts of heat?
How do winds and river plumes compete to control mixing?
Can a phytoplankton bloom feed oxygen depletion below the surface?
Why can dissolved oxygen rise beneath an oxygen minimum?
How does monsoon reversal affect the Somali Current?
How might density stay nearly unchanged as salinity and temperature both rise?
How can a cyclone leave a cold wake?
Why might oxygen and temperature correlate differently across depth bands?
How can eddies transport nutrients without vertical pumping?
What controls the persistence of a subsurface chlorophyll maximum?
Why would dissolved oxygen fall when a water mass ages?
What are the limits of using chlorophyll to estimate biomass?
Why can the Bay of Bengal be warm despite receiving heavy rainfall?
How do barrier layers alter storm cooling and heat storage?
Why can strong rainfall coexist with high sea surface temperatures?
What drives year to year changes in Indian Ocean upwelling?
How do Arabian Sea winter blooms affect oxygen demand at depth?
Why is a low oxygen reading alone insufficient to establish denitrification?
How can freshening restrict nutrient delivery?
Why might two floats disagree about the thermocline depth?
Why does a fluorescence signal decline at noon?
How does stratification affect oxygen replenishment?
Where does pressure enter a conductivity based salinity estimate?
Why can density gradients differ from temperature gradients?
How does CO2 uptake affect pH and shell formation?
Why does warming alter seawater oxygen saturation?
What is the connection between oxygen utilization and remineralization?
How do sampling frequency and sensor drift affect a trend?
How does wind driven transport cause coastal upwelling?
Why does a float surface after drifting at depth?'''.splitlines():add('science',a)
for i,a in enumerate('oxygen consumption and ventilation|river discharge and density stratification|salinity and temperature compensation|warm water and cyclone strength|oxygen stress and fish habitat|fronts and lateral stirring|convection and entrainment|pH and carbon uptake|mixing and light limitation|eddies and nutrient supply|denitrification and nitrogen loss|chlorophyll and backscatter|salinity and evaporation|heat flux and monsoon winds|thermocline tilt and sea level|primary production and export|cloud cover and ocean heating|upwelling and surface cooling|turbulence and mixed layer depth|oxygen saturation and respiration|phytoplankton growth and nitrate depletion|carbonate buffering and alkalinity|Rossby waves and heat redistribution|monsoon rain and the barrier layer|sea level and thermal expansion|solar heating and inversions|Argo drift and coverage|ocean colour and biomass|wind stress and ocean circulation|ventilation and carbon storage'.split('|')):
    add('science',rng.choice(['Explain the interaction between ','How would you investigate the link between ','What evidence links '])+a+'? Include a limitation.')
numeric(50)
for i in range(35):
    v=vs[i%7];sea=seas[i%2];z=17+i*24
    cause=['wind mixing','river runoff','circulation','biological uptake','light','carbon uptake','particle abundance'][i%7]
    add('mixed',f'Compare {v} in both seas at {z} m and explain how {cause} could affect the difference.')
    add('typo',f"{['temprature','salinty','dissovled oxygen','nitrat','chlorophyl','ph','backscater'][i%7]} in {sea} at {z+305} meteres")
    lo,hi=[(15,20),(34,35),(8,30),(3,8),(.1,.4),(7.9,8.1),(.001,.003)][i%7]
    add('range',[f'At what depths is {v} between {lo} and {hi} in the {sea}?',f'Where is {v} between {lo} and {hi} in the {sea} in 2021?',f'What is the mean {v} between {z} and {z+88} m in the {sea}?',f'At what pressure is {v} approximately {lo} in the {sea}?',f'Mean {v} in the {sea} at {z} m where temperature is between 5 and 25'][i//7])
    if i<30:add('statistics',[f'Correlation between temperature and {vs[1+i%6]} in {sea} at {z} m',f'Standard deviation of {v} in {sea} at {z} m',f'Annual trend of {v} in {sea} at {z} m from 2014 to 2023',f'75th percentile of {v} in {sea} at {z} m',f'Interquartile range of {v} in {sea} at {z} m'][i//6])
for c,items in [('ambiguous','What about it|Can you plot that|Compare them|What is higher|And deeper|At 12|Which was warmer|Give me the figures|How much|The other region|Why there|Use the earlier one|Compare at 200|Same time again|That value in winter|Plot the first one|How many observations there|How reliable is that|Calculate it|Switch the scope|Can I see it|Which year was that|Repeat the result|What did you use|Show those two'),('premise','Does every float measure oxygen|Is a missing value zero|Does warming always raise oxygen solubility|Can correlation alone prove causation|Is every negative nitrate value invalid|Is a decibar exactly a metre|Does chlorophyll always measure biomass directly|Does a shallow mixed layer guarantee a barrier layer|Is the sea equally salty everywhere|Does a QC flag of 1 remove all bias|Does a bloom always cause hypoxia|Can rain only cool the sea|Is the surface always warmer|Is warmer water always less dense regardless of salinity|Can a single oxygen profile prove climate change|Are all measurements independent|Is a larger sample always more representative|Does the absence of nitrate prove there is no productivity|Do satellites measure temperature at 500 metres directly|Does salinity alone set density|Is the pH scale linear|Can a median be interpreted as a maximum|Are all low oxygen observations sensor errors|Does solar radiation explain all heating|Is an inversion impossible'),('unsupported','Forecast oxygen in 2060|Predict salinity in 2050|Mean phosphate in Bay of Bengal at 250 m|Mean temperature in the Arctic Ocean at 25 m|Mean nitrate in the Caribbean Sea at 190 m|Mean silicate at 100 m|Mean temperature in 1818|Mean oxygen on Mars at 80 m|Mean temperature at 5000 m|Mean salinity at 9000 dbar|Mean pH in the Red Sea|Compare fish abundance at 70 m|Mean temperature in the Pacific Ocean|Mean salinity in the North Sea at 40 m|Mean oxygen in the Black Sea at 70 m|Mean temperature in the Southern Ocean at 90 m|Mean iron at 20 m in Arabian Sea|Mean alkalinity at 300 m|Mean ammonium at 100 m|Mean nitrate in 1990|Mean temperature in 2080|Mean pH in the Baltic Sea at 90 m|Mean temperature at 4400 dbar|Mean oxygen in the Atlantic Ocean at 9 m|Forecast chlorophyll in 2090')]:
    for q in items.split('|'):add(c,q+'?')
for i in range(45):
    v=vs[i%7]
    turns=[row('comparison',f'Compare {v} in both seas at {25+i*11} m')]
    if i<30:turns.append(row('graph',rng.choice(['Show the graph','Plot those results','Graph that','Can you chart this?'])))
    if i<6:
        for q in ['Use equal weight per float',f'Now at {i+145} m',f'And in {2019+i}?','Now in March','How many floats contributed?','Use equal weight per profile','Go back to the first comparison','What about salinity?','Undo the last change','Explain the chart']:turns.append(row('followup',q))
    else:turns.append(row('followup',[f'Now at {i+500} dbar',f'And in July {2010+i%14}?','Use equal weight per profile','How many floats contributed?','What about temperature?','Which one was higher?'][i%6]))
    chats.append(turns)
freeze('dev',chats)
