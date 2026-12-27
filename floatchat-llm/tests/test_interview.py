import unittest
from planner import local
from analytics import Plan
class InterviewTests(unittest.TestCase):
    def test_deep_oxygen(self):
        for q in ['Dissolve oxygen in arabian sea at 1050 meteres',
                  'Disolved O2 in Arabian Sea at 1050meters',
                  'Dissolved oxygen in Arabian Sea at 1050 m']:
            t,=local(q,[]).tasks
            self.assertEqual((t.variables,t.regions,t.depth,t.pressure),(['doxy'],['Arabian Sea'],1050,None))
        for unit in ['m','dbar']:
            self.assertIn('2,000 '+unit,local(f'oxygen at 2200 {unit}',[]).message)
    def test_level_is_not_a_second_measurement(self):
        for level,axis in [('the depth of 200 meteres','depth'),('a dpeth of 200 metres','depth'),
                           ('the pressure of 200 dbar','pressure')]:
            q='compare oxygen at bay of bengal and arabian sea at '+level
            t=local(q,[]).tasks[0]
            self.assertEqual((t.variables,t.group_by,getattr(t,axis)),(['doxy'],['region'],200))
        t=local('compare mean oxygen and depth in both seas at 200 m',[]).tasks[0]
        self.assertEqual(t.variables,['doxy','depth_m'])
    def test_saved_json(self):
        t=Plan.model_validate({'tasks':[dict(kind='inverse',variables=['ph'],bounds=[7.8,8.2])]})
        self.assertEqual(t.tasks[0].bounds,(7.8,8.2))
    def test_unsafe_units(self):
        for q in ['At what depth is oxygen between 5 and 10 mg/L?', 'Depth where salinity is 30 to 35 °C','Depth where temperature is 40–60 °F','Depth where nitrate is 25–10','Depths where pH is 7–8 PSU']:
            self.assertTrue(local(q,[]).message,q)
    def test_profile_limits(self):
        for v in ['SST','heat content','mixed layer depth']:
            self.assertTrue(local(f'At what depth is {v} between 10 and 20?',[]).message)
    def test_combined(self):
        t=local('What depths have nitrate between 5 and 20 while oxygen is between 10 and 40 in the Arabian Sea?',[]).tasks[0]
        self.assertEqual(t.bounds,(5,20))
        self.assertEqual([(c.variable,c.op,c.value) for c in t.conditions],[('doxy','>=',10),('doxy','<=',40)])
    def test_dates(self):
        t=local('What depths have temperatures between 15 and 20 degrees from 2020 to 2023 in the Arabian Sea?',[]).tasks[0]
        self.assertEqual((t.start,t.end,t.bounds),('2020-01-01','2023-12-31',(15,20)))
    def test_follow(self):
        context=[]
        for q in ['Depths with nitrate between 5 and 15 in the Arabian Sea in 2024','In the Bay of Bengal instead','Now 10-25','Use pressure instead','And in 2023']:
            plan=local(q,context)
            self.assertTrue(plan and plan.tasks,q)
            context.append(dict(question=q,plan=plan.model_dump(exclude_defaults=True)))
        t=plan.tasks[0]
        self.assertEqual((t.regions,t.output,t.start,t.bounds),(['Bay of Bengal'],'pressure','2023-01-01',(10,25)))
