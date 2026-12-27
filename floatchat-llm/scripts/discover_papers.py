import requests,json,concurrent.futures as cf
def find(q):
    r=requests.get('https://api.openalex.org/works',params={'search':q,'filter':'is_oa:true,type:article','per_page':60,'select':'title,doi,open_access,publication_year,primary_location'},timeout=30)
    if not r.ok:
        print(r.status_code,r.text[:150])
        return []
    return [a for a in r.json()['results'] if '.pdf' in (a['open_access']['oa_url'] or '') or 'frontiersin.org' in (a['open_access']['oa_url'] or '')]
with cf.ThreadPoolExecutor(4) as pool:
    result=list(pool.map(find,['Arabian Sea oxygen minimum zone ventilation','Bay of Bengal salinity stratification monsoon','Argo profiling floats quality control','biogeochemical argo oxygen sensors']))
json.dump(result,open('scripts/candidates.json','w'))
for group in result:
    print(len(group),[a['title'][:40] for a in group[:3]])
