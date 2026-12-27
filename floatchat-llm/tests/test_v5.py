"""Independent spot checks for diagnostics and persistence. No Gemini calls."""
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from conversation_engine import Conversation
import unittest
import numpy as np, pandas as pd
import memory_store as m
import qc_policy as qc
from analytics import ROOT,Task,Plan,cached_task
from assistant_engine import answer
from planner import local
class TestV5(unittest.TestCase):
    def test_corrections(self):
        with TemporaryDirectory() as td,patch.object(m,'DB',Path(td)/'memory.db'):
            flag=m.enabled.set(True)
            try:
                q='Average Argo temperature in the Arabian Sea in 2020'
                p=Plan(tasks=[Task(variables=['temperature'],regions=['Arabian Sea'],start='2020-01-01',end='2020-12-31',depth=15)])
                m.save(q,p.model_dump())
                self.assertEqual(m.reviewed(q).tasks[0].depth,15)
                self.assertIsNone(m.reviewed(q.replace('2020','2021')))
                m.forget(q)
                self.assertIsNone(m.reviewed(q))
            finally:m.enabled.reset(flag)
    def test_reuse(self):
        bot=SimpleNamespace(conversation=Conversation(),calls=0)
        q='Average salinity at 90 dbar in the Arabian Sea in 2023'
        r=answer(bot,q)
        self.assertTrue(answer(bot,q)['reused'])
        hit=cached_task.cache_info().hits
        r2=answer(bot,'Mean salinity at 90 dbar in the Arabian Sea in 2023')
        self.assertGreater(cached_task.cache_info().hits,hit)
        self.assertEqual(r['result'],r2['result'])
        self.assertNotEqual(r2['result'],answer(bot,'And in 2022?')['result'])
    def test_scope(self):
        self.assertEqual(local('At what depth is temperature 19 degrees?',[]).tasks[0].target,19)
        self.assertEqual(local('mean surface salinity in 2020',[],13).tasks[0].conditions[0].value,13)
        self.assertIsNotNone(local('At what depth?',[]).message)
    def test_dependency(self):
        with self.assertRaises(ValueError):Plan(tasks=[Task(variables=['temperature'],year_from=1)])
    def test_profiles(self):
        import gsw
        from scipy.integrate import trapezoid
        from scipy.interpolate import interp1d
        data=pd.read_parquet(ROOT/'diagnostics.parquet')
        selected=data[data.screened].dropna(subset=['mld','thermocline','halocline','pycnocline','heat100']).sample(15,random_state=462)
        for _,row in selected.iterrows():
            g=pd.read_parquet(ROOT/'prof_checked.parquet',filters=[('platform','=',int(row.platform)),('profile_index','=',int(row.profile_index)),('depth_m','<=',330)])
            g=g[(g.temperature_qc==1)&(g.salinity_qc==1)&(g.pressure_qc==1)&(g.temperature_spike!=1)&(g.salinity_spike!=1)&g.salinity.between(20,42)&g.temperature.between(np.select([g.depth_m<=50,g.depth_m<=200],[10,5],default=3),35)]
            z=g.depth_m.to_numpy()
            a=gsw.SA_from_SP(g.salinity,g.pressure,g.longitude,g.latitude)
            c=gsw.CT_from_t(a,g.temperature,g.pressure)
            rho=np.array(gsw.rho(a,c,0))
            threshold=float(interp1d(z,rho)(10))+.03
            j=next(k for k in range(len(z)) if z[k]>10 and rho[k]>=threshold)
            crossing=z[j-1]+(z[j]-z[j-1])*(threshold-rho[j-1])/(rho[j]-rho[j-1])
            self.assertAlmostEqual(row.mld,crossing,4)
            x=np.unique(np.r_[0,z[z<100],100])
            integral=trapezoid(interp1d(z,c,bounds_error=False,fill_value=(c.iloc[0] if hasattr(c,'iloc') else c[0],0))(x),x)
            self.assertAlmostEqual(row.heat100,integral*1025*3991.86795711963/1e9,5)
            for v,vals in [('thermocline',-g.temperature),('halocline',g.salinity),('pycnocline',rho)]:
                diffs=[]
                for k in range(1,len(z)):
                    dz=z[k]-z[k-1];mid=z[k]-dz/2
                    if 1<=dz<=25 and 10<=mid<=300:
                        slope=(np.asarray(vals,dtype=float)[k]-np.asarray(vals,dtype=float)[k-1])/dz
                        diffs.append((abs(slope) if v=='halocline' else slope,mid))
                self.assertAlmostEqual(row[v],max(diffs)[1],5)
if __name__=='__main__':unittest.main()
