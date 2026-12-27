"""Check the current GDAC index for unrepresented BGC platforms in our two study boxes."""
from pathlib import Path
import hashlib,json,datetime
import pandas as pd
from fetch_qc import cache,get
folder=cache.parent/'v8_inventory'
def main():
    folder.mkdir(exist_ok=True)
    name='argo_synthetic-profile_index.txt.gz'
    path=folder/name
    if not path.exists():
        response=get(name)
        path.write_bytes(response.content)
        (folder/'source.json').write_text(json.dumps(dict(source=response.url,modified=response.headers.get('Last-Modified'),retrieved=datetime.datetime.now(datetime.timezone.utc).isoformat(),sha256=hashlib.sha256(response.content).hexdigest(),doi='https://doi.org/10.17882/42182'),indent=2))
    x=pd.read_csv(path,comment='#',dtype={'date':str},encoding_errors='replace')
    x=x[x.date.ge('20190101')&x.latitude.ge(5)&x.longitude.between(50,96)&(x.latitude.le(23)|(x.longitude.lt(78)&x.latitude.le(25)))].copy()
    x['platform']=x.file.str.split('/').str[1]
    x['region']=x.longitude.lt(78).map({True:'ARABIAN_SEA',False:'BAY_OF_BENGAL'})
    x['in_v7']=x.platform.isin([f.split('_')[0] for f in json.loads((cache/'regional_files.json').read_text()) if f.endswith('_Sprof.nc')])
    x['url']='https://data-argo.ifremer.fr/dac/'+x.file
    x.to_csv(folder/'candidate_profiles.csv',index=False)
    print(x.groupby(['region','in_v7']).platform.nunique(),x.date.max())
    print(x[~x.in_v7].groupby('platform').date.agg(['min','max']).head(15))
if __name__=='__main__':main()
