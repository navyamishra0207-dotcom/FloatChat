"""Compare application results to pre-implementation independent SQL audit."""
import math,csv
from collections import defaultdict
import qc_policy
from llm_engine import FloatChat
from analytics import NAMES
from conversation_engine import Conversation

def main():
    qc_policy.adjusted.set(True)
    qc_policy.local_checks.set(True)
    b=FloatChat()
    b.offline=True
    pairs=defaultdict(dict)
    with open('reports/V8_sampling_audit.csv') as stream:
        for r in csv.DictReader(stream):
            pairs[r['field'],int(r['z'])][r['region']]=r
    flips=gaps=0
    for (v,z),pair in pairs.items():
        b.conversation=Conversation();b.last_response=None
        q=f"Compare {NAMES[v]} in both seas at {z} m"
        r=b.ask(q)
        assert r['result'],(q,r['answer'])
        out=r['result'][0]['outputs'][0]
        assert out['variable']==v
        audit=out['sensitivity']
        for region,ref in pair.items():
            a=audit['regions'][region]
            for key in ['reading','profile','float']:
                col=('level' if key=='reading' else key)+'_mean'
                assert math.isclose(a[key],float(ref[col]),rel_tol=1e-7),(q,key,a[key],ref[col])
            assert a['floats']==int(ref['n_floats']) and a['profiles']==int(ref['n_profiles'])
            assert audit['common_months']==int(float(ref['common_months'] or 0))
        if audit['reversal']:
            flips+=1
            assert 'ranking depends' in r['answer'],q
        if not audit['common_months']:
            gaps+=1
            assert 'No shared calendar months' in r['answer'],q
        print(q,'OK',flush=True)
    assert (len(pairs),flips,gaps)==(73,12,9)
    print('73 pairs, 12 reversals, 9 with no overlap')
if __name__=='__main__':main()
