"""Parameter registry coverage for local regional comparisons."""
from unittest import TestCase
from analytics import NAMES,SURFACE,DIAGNOSTICS
from regional_matrix import examples
from dialogue_v11 import route
from regional_language import regional_pair,regional_edit
from assistant_engine import graph_followup

class RegionalLanguage(TestCase):
    def test_registered_fields(self):
        for v,name in NAMES.items():
            for q in examples(name):
                with self.subTest(q=q):
                    plan=route(q,[],10)
                    self.assertEqual(len(plan.tasks),1)
                    task=plan.tasks[0]
                    self.assertEqual(task.variables,[v])
                    self.assertEqual(task.group_by,['region'])
                    self.assertEqual(task.statistic,'mean')
                    self.assertIsNone(task.depth)
                    self.assertIsNone(task.pressure)
                    self.assertIsNone(task.start)
                    self.assertFalse(task.regions)

    def test_level_compatibility(self):
        for v,name in NAMES.items():
            for unit in ['m','dbar']:
                q=f'Compare {name} in both seas at 1050 {unit} in 2021'
                with self.subTest(q=q):
                    p=route(q,[],10)
                    if v in DIAGNOSTICS|SURFACE:
                        self.assertTrue(p.message and not p.tasks)
                    else:
                        t=p.tasks[0]
                        self.assertEqual(t.variables,[v])
                        self.assertEqual(t.depth if unit=='m' else t.pressure,1050)
                        self.assertEqual(t.end,'2021-12-31')

    def test_switches_preserve_scope(self):
        old=dict(variables=['temperature'],group_by=['region'],statistic='median',start='2021-01-01',end='2021-12-31')
        for v,name in NAMES.items():
            with self.subTest(name=name):
                task=regional_edit('what about '+name+' instead',old).tasks[0]
                self.assertEqual(task.variables,[v])
                self.assertEqual(task.group_by,['region'])
                self.assertEqual(task.statistic,'median')
                self.assertEqual(task.start,'2021-01-01')
                self.assertEqual(task.end,'2021-12-31')

    def test_reject_unmatched_filters(self):
        for q in ['Arabian Sea oxygen at 100 m vs Bay of Bengal oxygen at 200 m',
                  'Arabian Sea salinity vs Bay of Bengal pH',
                  'compare temperature in both seas where salinity exceeds 34',
                  'compare temperature in both seas at 300 feet',
                  'compare oxygen in both regions in 2020 vs 2024',
                  'compare mean salinity vs median salinity in both seas',
                  'compare nitrate in both seas and explain why',
                  'compare temperature on Mars in both seas']:
            with self.subTest(q=q):
                p=regional_pair(q)
                self.assertTrue(p is None or not p.tasks)
    def test_time_windows_and_phrasing(self):
        for q in ['Compare oxygen in both seas from 2020 to 2023',
                  'Which has more oxygen, Arabian Sea or BoB between 2020 and 2023?',
                  'AS vs BoB: dissolved oxygen 2020-2023',
                  'Oxygen in the Arabian Sea compared to that in the Bay of Bengal in 2020–2023']:
            with self.subTest(q=q):
                t=route(q,[],10).tasks[0]
                self.assertEqual((t.start,t.end),('2020-01-01','2023-12-31'))
                self.assertEqual(t.variables,['doxy'])
                self.assertEqual(t.group_by,['region'])
                change=regional_edit('now from 2019 to 2021',t.model_dump(exclude_defaults=True))
                self.assertEqual(change.tasks[0].end,'2021-12-31')

    def test_graph_only(self):
        for q in ['Show both on one graph','bar chart please','plot both side by side','Visualise those results']:
            self.assertTrue(graph_followup(q))
        for q in ['Show both on one graph in 2020','plot nitrate at 50 m','Plot the median instead']:
            self.assertFalse(graph_followup(q))

