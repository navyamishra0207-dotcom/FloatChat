import unittest,hashlib,json,math
from pathlib import Path
from analytics import Task,run,Plan
from constraints_v9 import validate
from dialogue_v8 import interpretation
import qc_policy

class V9(unittest.TestCase):
    def setUp(self):
        for flag in (qc_policy.adjusted,qc_policy.local_checks):
            self.addCleanup(flag.reset,flag.set(True))
    def test_nitrate_netcdf_reference(self):
        out=run([Task(variables=['nitrate'],depth=10.,group_by=['region'])])[0]['outputs'][0]
        for row,(n,m) in zip(sorted(out['rows'],key=lambda a:a['region']),[(370,1.643668196),(299,.2974919257)],strict=True):
            self.assertEqual(n,row['count'])
            self.assertAlmostEqual(m,row['mean'],6)
        self.assertEqual(sum(a['negative_estimates'] for a in out['qc_audit']),271)
        t=Task(variables=['nitrate'],depth=10.,group_by=['region'],delayed=True)
        out=run([t])[0]['outputs'][0]
        self.assertEqual(sum(a['retained'] for a in out['qc_audit']),sum(a['count'] for a in out['rows']))
    def test_crossings(self):
        q='Depth of the 19 degree isotherm in Arabian Sea in July 2021'
        p=interpretation(q,[],10)
        self.assertEqual(p.tasks[0].months,[7])
        a=run(p.tasks)[0]['outputs'][0]['rows'][0]
        self.assertEqual(a['count'],243)
        self.assertAlmostEqual(a['median'],185.26,2)
        self.assertFalse(validate(q+' at night',p).tasks)
        self.assertFalse(validate(q.replace('July','August'),p).tasks)
    def test_depth(self):
        out=run([Task(kind='correlation',variables=['temperature','doxy'],regions=['Arabian Sea'])])[0]['outputs'][0]
        self.assertEqual(out['rows'][0]['count'],120512)
        bands={r['depth_m']:r for r in out['conditioned']}
        for z,n,coef in [(100,968,.901),(200,1105,-.681)]:
            self.assertEqual(bands[z]['pairs'],n)
            self.assertAlmostEqual(bands[z]['correlation'],coef,3)
    def test_release(self):
        import pandas as pd,numpy as np
        folder=Path('Data/v9_core')
        f=folder/'core2026.parquet'
        if not f.exists():self.skipTest('Optional GDAC release missing')
        meta=json.loads((folder/'manifest.json').read_text())
        self.assertEqual(meta['sha256'],hashlib.sha256(f.read_bytes()).hexdigest())
        for v in ['temperature','salinity']:
            x=pd.read_parquet(f,filters=[('depth_m','>=',95.),('depth_m','<=',105.)])
            x=x[x.time_qc.eq(1)&x.position_qc.eq(1)&x.pressure_qc.eq(1)&x[v+'_qc'].eq(1)&x[v+'_spike'].ne(1)&x[v].between(*( (5,35) if v=='temperature' else (20,42)))]
            p=interpretation(f'Compare {v} in both seas at 100 m in 2026',[],10)
            rows=run(p.tasks)[0]['outputs'][0]['rows']
            self.assertEqual(len(rows),2)
            for a in rows:
                y=x.loc[x.region==a['region'],v].astype(float)
                self.assertEqual(a['count'],len(y))
                self.assertAlmostEqual(a['mean'],y.mean(),6)
    def test_facets(self):
        from evidence_v9 import recover_facets,trace
        text,hits=recover_facets('Do river runoff and winds affect mixing in Bay of Bengal?','',[])
        trace(dict(answer=text,sources=hits))
        self.assertTrue(hits and hits[0]['claims'])
        self.assertTrue(all(q['index_row'] for q in hits[0]['spans']))
    def test_grid(self):
        t=Task(variables=['salinity'],group_by=['region'],weighting='grid',depth=100.)
        out=run([t])[0]['outputs'][0]
        for row in out['rows']:
            s=out['sensitivity']['regions'][row['region']]
            self.assertEqual(row['mean'],s['grid'])
            self.assertGreater(s['occupied_cells'],1)
            self.assertLessEqual(s['omit_one_min'],s['reading'])
            self.assertGreaterEqual(s['omit_one_max'],s['reading'])
