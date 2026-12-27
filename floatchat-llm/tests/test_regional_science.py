import re
from unittest import TestCase
from analytics import NAMES, SURFACE, DIAGNOSTICS
from regional_science import resolve,render,library,LIBRARY,select
from response_plan import style
from synthesis_v11 import publication

class RegionalScience(TestCase):
    def test_notes(self):
        db=library(LIBRARY.stat().st_mtime_ns)
        self.assertEqual(set(NAMES),set(db['fields']))
        for v,n in NAMES.items():
            q=f'What could explain the differences in {n} between the two regions?'
            with self.subTest(v=v):
                req=resolve(q,[])
                self.assertEqual(req.fields,[v])
                text,hits=render(req,style(q,req.plan),'')
                self.assertGreaterEqual(len({publication(h['url']) for h in hits}),2)
                body=text.split('**Scientific references**')[0]
                for i,h in enumerate(hits,1):
                    self.assertIn(h.get('claims',[h['text']])[0]+f' [{i}]',body)
                    self.assertIn(h.get('doi') or h['url'],text)
                    self.assertTrue(all(span in h['text'] for span in h['evidence']))
                    self.assertTrue(h['url'].startswith('https://'))
                self.assertFalse(req.plan.tasks)
    def test_new_topic_and_unknown_mechanism(self):
        hist=[dict(regional_fields=['nitrate'],plan={'science':'nitrate'})]
        for s in ['What is pressure?', 'Why is the sky blue?', 'Explain seawater pH',
                  'Compare oxygen in both regions at 50 m', 'Show me a graph',
                  'Why is the Pacific saltier than the Arabian Sea?',
                  'Why does phosphate differ across both basins?']:
            with self.subTest(s=s):self.assertIsNone(resolve(s,hist))
    def test_followup_after_graph(self):
        old=dict(variables=['doxy'],group_by=['region'],depth=10)
        for level in [10,200,1050]:
            old['depth']=level
            for q in ['Why?','How come?', 'What explains this difference?', 'Why are the values different?',
                      'Explain that chart', 'Could you break that down?']:
                with self.subTest(q=q,level=level):
                    req=resolve(q,[dict(plan=dict(anchor=[old]))])
                    self.assertTrue(req.linked)
                    self.assertEqual(req.level,level)
                    keys=select('doxy',req,library(LIBRARY.stat().st_mtime_ns))
                    if level==10:
                        self.assertIn('photosynthesis',keys)
                        self.assertNotIn('resp',keys)
                    else:self.assertIn('resp',keys)
    def test_no_fake_depth_or_source(self):
        for v in DIAGNOSTICS|SURFACE:
            req=resolve(f'Why does {NAMES[v]} differ between both seas at 500 m?',[])
            self.assertTrue(req.plan.message)
        req=resolve('Why does dissolved oxygen differ across both regions?',[])
        self.assertIsNone(resolve('Why do they differ?',[]))
        self.assertEqual(req.fields,['doxy'])
    def test_alternate_phrasing(self):
        for s,v in [('Why is the Arabian Sea saltier than the Bay of Bengal?','salinity'),
                    ('What drives oxygen differences between AS and BoB?','doxy'),
                    ('What causes the gap in NO3 across both seas?','nitrate'),
                    ('Why does dissolve oxygen vary between the two basins?','doxy'),
                    ('How come salinty differs in BoB vs Arabian Sea?','salinity'),
                    ('What are the main reasons for different O2 saturation between the two seas?','oxygen_sat')]:
            with self.subTest(s=s):self.assertEqual(resolve(s,[]).fields,[v])


    def test_original_passages(self):
        from regional_science import support
        db=library(LIBRARY.stat().st_mtime_ns)
        for key in db['passages']:
            hit=support(db,key,db['facts'][key][1])
            self.assertTrue(hit['source'].startswith('v10/'))
            self.assertIn(hit['evidence'][0],hit['text'])
        changed=dict(db,passages={'cool':[0,'mismatch','unverified']})
        self.assertTrue(support(changed,'cool',db['facts']['cool'][1])['source'].endswith('-summary.txt'))

    def test_depth_switch(self):
        prev=[dict(regional_fields=['doxy'],plan={'anchor':[dict(group_by=['region'],variables=['doxy'],depth=200)]})]
        for q in ['What about the surface?', 'Why are the values different near the surface?']:
            req=resolve(q,prev)
            self.assertFalse(req.linked)
            self.assertEqual(req.level,0)
        for q,expected in [('Why did the ranking change?', 'reeval'),('What role does stratification play?', 'isolation'),
                           ('Is that because of temperature?', 'solubility')]:
            req=resolve(q,prev)
            self.assertTrue(req.linked)
            self.assertIn(expected,select('doxy',req,library(LIBRARY.stat().st_mtime_ns)))
