"""Offline verification of the V8 release contract."""
import unittest, json, hashlib
from pathlib import Path
import duckdb
from analytics import Task,Plan,run
from sampling_v8 import crossings
from dialogue_v8 import interpretation
from response_writer import scientific
from types import SimpleNamespace
import qc_policy

class Release(unittest.TestCase):
    def setUp(self):
        for k in (qc_policy.adjusted,qc_policy.local_checks):
            token=k.set(True)
            self.addCleanup(k.reset,token)
    def test_weight(self):
        for w,value in [('profile',7.36801227087),('float',9.14433328209),('reading',9.50777423324),('month',14.51574329233)]:
            t=Task(variables=['doxy'],group_by=['region'],depth=200.,weighting=w,common=w=='month')
            o=run([t])[0]['outputs'][0]
            self.assertAlmostEqual(o['rows'][0]['mean'],value,6)
        self.assertEqual(o['rows'][1]['months_observed'],60)
    def test_gates(self):
        t=Task(variables=['ph'],depth=200.,group_by=['region'],common=True)
        self.assertEqual(run([t])[0]['outputs'][0]['rows'],[])
        t=Task(variables=['nitrate'],depth=200.,group_by=['region'],minimum_floats=4)
        self.assertEqual([r['region'] for r in run([t])[0]['outputs'][0]['rows']],['BAY_OF_BENGAL'])
        for k in ['sst','sigma0']:
            with self.assertRaises(ValueError):Task(variables=[k],start='2026-01-01',end='2026-12-31')
        with self.assertRaises(ValueError):Task(variables=['salinity'],weighting='profile',group_by=['year'])
    def test_crossings(self):
        with duckdb.connect() as db:
            db.execute("create table sample as select 'Bay' as region, 1 as time, 'file' as source_file, 3 as platform, * from (values (1,0,11,20),(1,1,21,10),(1,2,31,20),(2,0,12,15),(3,0,2,9),(3,1,62,20),(4,0,12,10),(4,2,22,20),(5,0,9,10),(5,1,13,12)) t(profile_index,level_index,depth_m,temperature)")
            for mode,z in [('shallowest',16),('deepest',26)]:
                t=Task(kind='inverse',variables=['temperature'],target=15.,crossing=mode)
                base,args=crossings(db,' from sample where true',[],t)
                rows=db.execute('select profile_index,depth_m'+base+' order by 1',args).fetchall()
                self.assertEqual(rows,[(1,z),(2,12)])
    def test_unverified(self):
        hit={'text':'Source claim.','source':'s','evidence':['Source claim.'],'url':'https://example.org'}
        s,_=scientific('Source claim. [1]\nUnsupported factual sentence.',[hit],SimpleNamespace(depth='brief'))
        self.assertNotIn('Unsupported',s)
    def test_release_data(self):
        folder=Path('Data/v8_inventory')
        if not (folder/'manifest.json').exists():self.skipTest('Separate release not installed')
        m=json.loads((folder/'manifest.json').read_text())
        self.assertEqual(hashlib.sha256((folder/'bgc2026.parquet').read_bytes()).hexdigest(),m['sha256'])
        for file,meta in m['files'].items():
            self.assertEqual(hashlib.sha256((folder/file).read_bytes()).hexdigest(),meta['sha256'])
        import pandas as pd
        x=pd.read_parquet(folder/'bgc2026.parquet')
        self.assertTrue(x.year.eq(2026).all())
        for name,k in [('oxygen','doxy'),('nitrate','nitrate'),('pH','ph'),('chlorophyll','chlorophyll'),('backscatter','bbp700')]:
            if name=='backscatter':name='bbp700'
            p=interpretation('Compare '+name+' in both seas at 100 m in 2026',[],10)
            self.assertTrue(p and p.tasks,name)
            out=run(p.tasks)[0]['outputs'][0]
            a=x[x.time_qc.eq(1)&x.position_qc.eq(1)&x.pressure_qc.eq(1)&x.depth_m.between(95,105)&x[k+'_qc'].eq(1)&x[k].notna()]
            if k not in ('ph','nitrate'):a=a[a[k]>=0]
            expected=a.groupby('region')[k].agg(['mean','size'])
            self.assertEqual(len(expected),len(out['rows']))
            for row in out['rows']:
                self.assertEqual(expected.loc[row['region'],'size'],row['count'])
                self.assertAlmostEqual(expected.loc[row['region'],'mean'],row['mean'],4)
    def test_options(self):
        from dialogue_v8 import amendments
        for q,w in [('with equal weight per profile','profile'),('giving each float equal weight','float'),('by reading','reading')]:
            self.assertEqual(amendments(q)[1]['weighting'],w)
if __name__=='__main__':unittest.main()
