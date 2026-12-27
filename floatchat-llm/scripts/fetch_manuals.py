import requests,json,pymupdf
from pathlib import Path
base='https://repository.oceanbestpractices.org/server9/api/'
root=Path('knowledge_base')
def get(route):
    r=requests.get(base+route,timeout=18)
    r.raise_for_status()
    return r.json()
register=json.loads((root/'manuals.json').read_text()) if (root/'manuals.json').exists() else {}
for handle in ['2355','346']:
    try:
        item=get('pid/find?id=11329/'+handle)
        print(item['name'],flush=True)
        bundles=get('core/items/'+item['uuid']+'/bundles')['_embedded']['bundles']
        for b in bundles:
            if b['name']!='ORIGINAL':continue
            for f in get('core/bundles/'+b['uuid']+'/bitstreams')['_embedded']['bitstreams']:
                if not f['name'].lower().endswith('.pdf'):continue
                url=base+'core/bitstreams/'+f['uuid']+'/content'
                data=requests.get(url,timeout=35).content
                with pymupdf.open(stream=data,filetype='pdf') as doc:
                    print(len(doc),ascii(doc[0].get_text()[:120]))
                name='qc_manuals/Argo-'+handle+'.pdf'
                (root/name).write_bytes(data)
                register[name]=url
                break
    except Exception as err:print(str(err)[:180])
if register:(root/'manuals.json').write_text(json.dumps(register,indent=2))
