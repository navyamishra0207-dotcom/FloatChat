"""Generate a fresh numerical benchmark with expected plans chosen before seeing app replies."""
import random,json,hashlib
from pathlib import Path
def freeze():
    random.seed(910273)
    cases=[]
    for i in range(12):
        sea=random.choice(['Arabian Sea','Bay of Bengal'])
        yr=random.randint(2019,2025)
        z=random.randint(17,370)
        m=random.choice(['April','March','August','November'])
        core=random.choice(['temperature','salinity'])
        cases.append(dict(sea=sea,year=yr,z=z,m=m,core=core,questions=[
            f'Mean {core} in {sea} at {z} m in {m} {yr}',
            f'Now at {z+17} m',
            'Give me the graph for that']))
    for i in range(8):
        yr=random.randint(2019,2025)
        sea=random.choice(['Arabian Sea','Bay of Bengal'])
        m=random.choice(['July','February','May','September'])
        target=random.randint(13,23)
        cases.append(dict(year=yr,sea=sea,m=m,target=target,questions=[
            f'What is the mean depth of the {target} degree isotherm in the {sea} in {m} {yr}?',
            'Use the deepest crossing instead',
            'And in October?']))
    path=Path('tests/fixtures/v9_holdout.json')
    with path.open('x') as f:json.dump(cases,f,indent=2)
    print(hashlib.sha256(path.read_bytes()).hexdigest())
if __name__=='__main__':freeze()
