"""Benchmark specification. Expected scopes are independent of the text planner."""
import json
from evaluate_app import science
from pathlib import Path
cases=science()
def add(kind,q,**kw):
    cases.append(dict(id=len(cases)+1,kind=kind,q=q,**kw))
A,B='Arabian Sea','Bay of Bengal'
names=dict(temperature='temperature',salinity='salinity',doxy='dissolved oxygen',chlorophyll='chlorophyll-a',nitrate='nitrate',ph='pH',bbp700='particle backscatter',sigma0='potential density anomaly',ct='Conservative Temperature',mld='mixed layer depth',thermocline='thermocline depth',halocline='halocline depth',pycnocline='pycnocline depth',heat100='upper 100 m heat content',aou='apparent oxygen utilization',oxygen_sat='oxygen saturation',sst='NOAA sea surface temperature')
for i in range(30):
    sea=[A,B][i%2];year=2019+i%7;v=['temperature','salinity','doxy'][i%3];stat=['mean','median','maximum','minimum','std'][i%5]
    level=[30,60,80,125,175,250,400,550,700,900][i//3]
    u='m' if i%4<2 else 'dbar'
    title='sample standard deviation' if stat=='std' else stat
    q=[f'What was the {title} {names[v]} at {level} {u} in the {sea} in {year}?',f'{sea}, {year}: give me the {title} of {names[v]} at {level} {u}.',f'For {year} in the {sea}, calculate {title} {names[v]} at {level} {u}.'][i%3]
    add('numeric',q,sea=sea,v=v,year=year,stat=stat,level=level,u=u)
for i in range(25):
    p=cases[25+i]
    sea,y,z=p['sea'],p['year'],p['level']
    stat=p['stat'];u=p['u'];v=p['v']
    if i%5==0:y=2019+(y-2019+3)%7;q=f'And for {y}?'
    if i%5==1:sea=B if sea==A else A;q='Now the other sea, please.'
    if i%5==2:z+=25;q=f'Same calculation at {z} {u} instead?'
    if i%5==3:stat='median';q='Can you use the median instead?'
    if i%5==4:v='salinity' if v!='salinity' else 'temperature';q=f'How about {v} instead?'
    q=['','Please, ','One more thing, ','Keeping everything else fixed, ','For comparison, '][i//5]+q
    add('followup',q,parent=p['id'],sea=sea,v=v,year=y,stat=stat,level=z,u=u)
for i in range(30):
    v=['temperature','salinity','doxy'][i%3];sea=[A,B][i%2];level=50+25*(i//2)
    transform=['difference','trend','anomaly','confidence','percent'][i%5]
    if transform=='percent':v='doxy'
    op={'difference':'signed change from the first to last year','trend':'linear trend','anomaly':'annual anomalies relative to the period mean','confidence':'95% confidence interval of the mean across years','percent':'percentage change from the first to last year'}[transform]
    add('multi',f'Calculate the {op} of annual mean {names[v]} at {level} dbar in the {sea} from 2019 to 2025.',sea=sea,v=v,stat='mean',transform=transform,year=None,level=level,u='dbar')
for i,v in enumerate(list(names)[7:]*2):
    sea=A if i<10 else B;y=2021+i%5;stat='median' if i<10 else 'mean'
    point=v in ['ct','sigma0','aou','oxygen_sat']
    layer=' at 120 dbar' if point else ''
    add('advanced',f'Find the {stat} {names[v]}{layer} in the {sea} during {y}.',sea=sea,v=v,year=y,stat=stat,level=120 if point else None,u='dbar')
for i in range(15):
    v=['nitrate','ph','bbp700','chlorophyll','doxy'][i%5];sea=[A,B][i%2];year=2025 if sea==B else 2024;z=[30,80,180][i//5]
    add('bio',f'In the {sea} in {year}, what is the median {names[v]} in the upper {z} metres?',sea=sea,v=v,year=year,level=z,u='top',stat='median')
for i in range(15):
    sea=[A,B][i%2];y=2019+i%7;z=20*(i+2);v=['temperature','salinity','doxy'][i%3]
    alias=['temprature','salinty','disolved oxygen'][i%3]
    add('informal',f'hey whats avg {alias} {sea} {y} at {z}m pls',sea=sea,v=v,year=y,stat='mean',level=z,u='m')
for q in ['What about there?','And the other one?','Compare them again.','At what depth?','Was it higher then?','Show the same graph','What is the mean?','At 85 dbar in 2020?','How many of those were missing?','Which side is better?','Use the previous variable.','Do that for the other year','What was it in May?','What changed between those two?','What is the percentage?']:add('ambiguous',q)
for q in ['Temperature in 2017 in the Arabian Sea','Mean salinity in the Atlantic in 2021','Give me wind speed over the Bay in June 2023','Oxygen at 2800 dbar in 2021','Dissolved oxygen next year in Mumbai','Compare sea surface height in both seas','How much rainfall was measured by these floats in 2025?','Find the wave height at noon yesterday','Estimate tuna catch in 2023 in the Arabian Sea','Sea level in the Mediterranean in 2020','What is the mean salinity at -50 dbar?','Give me air pressure in Chennai in 2024','Average phosphate concentration in the Bay in 2024','Give a guaranteed temperature forecast for 2030','Can I get ocean currents in the Pacific in 2022?']:add('unsupported',q)
for q in ['During the warmest year by mean temperature at 80 dbar in the Arabian Sea, what was mean dissolved oxygen at that pressure?', 'Find the three coldest years by average Bay of Bengal temperature at 250 metres.', 'Where was oxygen highest between 350 and 600 dbar in the Arabian Sea in 2020?', 'At what depth was temperature 17 plus or minus 0.2 degrees Celsius in the Bay of Bengal in 2021?', 'Compare surface salinity in the upper 12 m in both seas in July 2023.', 'How many floats measured pH in the Bay of Bengal in 2020?', 'Was nitrate correlated with dissolved oxygen deeper than 300 metres in the Arabian Sea in 2024?', 'Give me seasonal median temperature at 75 dbar in the Bay in 2023.', 'In 2022 how many temperatures exceeded 29 degrees Celsius in the top 10 metres of the Arabian Sea?', 'Which had the higher median nitrate at 100 dbar in 2025, the Bay or the Arabian Sea?']:add('heldout',q)
assert len(cases)==len({r['q'] for r in cases})==200
Path('tests/fixtures/cases.json').write_text(json.dumps(cases,indent=2),encoding='utf8')
