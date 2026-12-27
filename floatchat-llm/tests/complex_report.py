from complex_live import OUT,QUESTIONS
import json,re
notes=[
('Near-surface salinity','35.9289 vs 32.7411 PSU','Evaporation and freshwater inputs are plausible regional mechanisms. The means weight observations, not equal areas.'),
('Low oxygen','2.6846 µmol/kg','The threshold selects 4,633 low-oxygen observations. The mean does not describe the whole depth band.'),
('Runoff and salinity','32.4340–33.8497 PSU','Eleven months have fewer than 30 observations. Month-to-month differences may reflect changing float locations.'),
('Subsurface comparison','12.3653 vs 10.1285 °C, 35.5074 vs 35.0482 PSU','Transport can redistribute salt. The cited studies do not quantify the effect at exactly 500 dbar.'),
('Monsoon winds','24.2772–25.4188 °C','Annual variation is not a trend test. Five annual means cannot isolate wind effects.'),
('Warm-water salinity','33.0381 PSU','The temperature threshold applies to the same observations as the salinity estimate.'),
('Screened maximum','30.9270 °C','This is a single screened measurement. The papers do not establish the cause of that event.'),
('Oxygen ventilation','3.3619 vs 7.8696 µmol/kg','Ventilation and oxygen consumption can vary independently. Pressure tolerance is ±5 dbar.'),
('Temperature and depth','284.0591 m median','The range is 81.5049–422.9680 m. A temperature band cannot identify the thermocline. The definition was checked against NOAA. The local file is a labeled paraphrase.'),
('Barrier layers','27.7381 °C and 34.0493 PSU','The 301 measurements per variable do not directly measure vertical heat flux or establish a barrier layer.')]
lines=['# FloatChat | Ten-question audit','The ten prompts below ran in fresh Streamlit sessions. Independent calculations used the local cleaned INCOIS and oxygen Parquet files with matching screening, dates, ranges and thresholds. The citation check matched evidence against normalized text on the cited PDF pages or the local reference summary. The explanations were reviewed for relevance and scope.','Regional pairs list the Arabian Sea first, followed by the Bay of Bengal. Values reflect provisional screening. Official quality flags were unavailable.','| Test | Verified result | Cited claims |','|---|---|---:|']
details=[]
for n,(title,result,note) in enumerate(notes,1):
    d=json.loads((OUT/f'{n}.json').read_text(encoding='utf8'))
    a=d['response']
    science=a['answer'].split('**Scientific context**')[-1].strip()
    refs=re.findall(r'\[(\d+)\]',science)
    lines.append(f'| {n}. {title} | {result} | {len(refs)} |')
    details.extend([f'## {n}. {title}',QUESTIONS[n-1],f'**{result}**. {note}'])
    if n in (3,5):
        details+=['| Period | Mean | Observations |','|---|---:|---:|']
        for row in a['result']['rows']:
            details.append(f"| {row['period']} | {row['mean']:.4f} | {row['count']:,} |")
    details.append('### Scientific context from the app')
    def link(m):
        hit=a['sources'][int(m[1])-1]
        loc=hit['url']+(f"#page={hit['page']}" if hit['page'] else '')
        label=f"Source {m[1]}, PDF p. {hit['page']}" if hit['page'] else 'NOAA, paraphrased'
        return f'[{label}]({loc})'
    details.append(re.sub(r'\[(\d+)\]',link,science))
    details.append(f'[Full response, evidence and query plan]({n}.json)')
details.extend(['## Reproduction','Run `venv\\Scripts\\python.exe complex_verify.py` to check saved answers locally. Run `venv\\Scripts\\python.exe complex_live.py` to replace them with a new live run using Gemini. Generated explanations can change. The report describes the reviewed run.'])
(OUT/'report.md').write_text('\n'.join(lines)+'\n\n'+'\n\n'.join(details).replace('\n\n|','\n|'),encoding='utf8')
