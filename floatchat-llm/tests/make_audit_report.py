from audit_twenty import ROOT,cases
import json,re
from pathlib import Path
notes=[
'Arabian Sea pH comes from one float. Neither basin covers all 84 months. The dates do not overlap.',
'5,550 retained readings. The statistic is a median of measured pH values.',
'The 2022 sample is empty. The app correctly declines the comparison.',
'The two windows have 81 and 12 nitrate readings respectively. These are independent samples.',
'3,801 paired levels. The requested boundary is strictly deeper than 200 m.',
'843 paired levels. The sign reversal describes different depth intervals and does not establish causality.',
'Calendar months pool all available years. Uneven year and float coverage can affect this ranking.',
'The two smallest medians now appear in increasing order.',
'13,494 Arabian Sea and 896 Bay readings. The wavelength is 700 nm and the backscatter unit is inverse metres.',
'157 paired synthetic levels. A weak positive correlation does not imply that the sensors measure the same property.',
'The position, float, cycle, date and depth agree with the independently selected maximum.',
'4,149 matching levels. Both variables must pass their own flags and screens.',
'2,360 readings. The answer reports sampled depths rather than one interpolated crossing per profile.',
'Calendar-year seasonal bins. DJF pools January, February and December of 2023.',
'This follow-up changes basin, vertical coordinate and statistic. All four sample standard deviations match.',
'The original 5–15 m interpretation was wrong. The corrected surface interval has 972 Arabian Sea and 299 Bay readings. Literature supports the mechanism without identifying the cause of this specific difference.',
'Respiration consumes oxygen while ventilation supplies it. The cited studies discuss the balance and its regional context.',
'The initial retrieval missed the relevant Argo FAQ. The corrected result describes non-photochemical quenching and its effect on fluorescence yield.',
'The guide distinguishes raw from adjusted QC and describes adjusted uncertainty. Delayed mode is one adjustment pathway. Real-time adjusted data can also exist. The app uses only the supported claims.',
'No 2019 pH sample exists. The 2025 mean describes sampled levels from April through December. No endpoint change can be calculated.']
lines=['# FloatChat verification · 20 live questions','',
'All 20 questions were sent through the adjusted-data FloatChat backend with Gemini. Five depended on prior turns. Cases 8, 16, 18, 19 and 20 received additional live checks. The final replay used recorded model plans and research responses with fresh local calculations. It does not predict every future model response.','',
'The pacing log recorded 95 attempts, including follow-up routing and evidence checks, with at most 12 in any rolling 60 seconds. These are local counts for this run.','',
'## How to interpret the checks','',
'The reference code uses pandas on the same prepared Argo files with independently written filters. It checks the calculations and sampling windows. It cannot detect every upstream instrument or processing error. All 17 data-bearing questions were checked numerically or for missing coverage. Four included scientific explanations, with one question in both sets. Each numbered citation was checked for a matching URL, passage, and page where applicable in the local index. The surrounding passage matters when an excerpt covers several fields.','',
'Data come from [Argo GDAC](https://doi.org/10.17882/42182). The app requires adjusted measurements with good flags and adds local checks. See [data methods](../docs/ADJUSTED.md) and [official flag guidance](https://argo.ucsd.edu/data/how-to-use-argo-files/). The geographic boxes approximate the basins. All aggregates are observation-weighted.','',
'## Questions and results','']
for i,(parent,q) in enumerate(cases,1):
    r=json.loads((ROOT/f'replay{i:02}.json').read_text(encoding='utf8'))
    answer=r['answer'].split('[Argo GDAC')[0].strip()
    def link(m):
        h=r['sources'][int(m[1])-1]
        page=h.get('page')
        return f"[Source {m[1]}"+(f", p. {page}" if page else '')+']('+h['url']+(f'#page={page}' if page else '')+')'
    answer=re.sub(r'\[(\d+)\]',link,answer)
    lines.extend([f'### {i}. {q}',''])
    if parent:lines.extend([f'*Follow-up to question {parent}.*',''])
    lines.extend([answer,'','**Verification**  ',notes[i-1],'',f'[Calculation and evidence](audit20/replay{i:02}.json)',''])
lines.extend(['## Reproduce the checks','','Run these commands in the project environment. The first two work offline with the saved responses. The last uses Gemini quota and replaces the live records.','','    python audit_reference.py','    python verify_twenty.py','    python audit_twenty.py'])
Path('reports/AUDIT_20.md').write_text('\n'.join(lines),encoding='utf8')
