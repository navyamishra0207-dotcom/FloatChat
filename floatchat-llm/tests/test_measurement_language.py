"""Cross-product tests for point measurements, limits and conversational scope."""
from unittest import TestCase
from unittest.mock import Mock
from planner import make_plan, local, normalize
from analytics import NAMES,DIAGNOSTICS,SURFACE
from assistant_engine import enforce_units

FIELDS={
    'temperature':['temperature','temprature','temperture','temparature','tempratuer','temp'],
    'salinity':['salinity','salinty','salinitiy','salintiy','PSAL'],
    'doxy':['dissolve oxygen','disolved oxgen','dissovled oxygen','oxyegn','O₂','DOXY'],
    'nitrate':['nitrate','nitrat','nitrtae','NO3','NO₃'],
    'ph':['pH','PH level','ph value'],
    'chlorophyll':['chlorophyll-a','chlorophyl','chl-a','Chl a','chloropyhll a'],
    'bbp700':['bbp700','backscater','particle backscattering','backscatter at 700 nm'],
    'oxygen_sat':['O2 saturation','oxygen saturaton','dissolved oxygen saturation'],
    'sigma0':['potential densitty anomaly','sigma 0','sigma₀'],
    'ct':['conservtive temperature','CT'],
    'aou':['AOU','apparent oxygen utilisation','aparent oxygen utilization'],
    'pressure':['pressure','presure'],
    'depth_m':['depth','dpeth']}
LEVELS=[('0 m',0,'depth'),('12.5meters',12.5,'depth'),('50 mtrs',50,'depth'),
        ('500 meteres',500,'depth'),('1,050 metres',1050,'depth'),('1500m',1500,'depth'),
        ('1,999 m',1999,'depth'),('2000 m',2000,'depth'),('25 dbar',25,'pressure'),
        ('250 DBARS',250,'pressure'),('1050 decibars',1050,'pressure'),('2000dbar',2000,'pressure')]
PHRASES=[
    'What is the {v} in the Arabian Sea at {z}?',
    'Could you tell me the average {v} at {z} in Arabian Sea?',
    'At {z}, show me {v} for the Arabian Sea',
    'Arabian Sea {v} at {z}',
    'Give me the {v} at {z} in the Arabain Sea']
class Measurements(TestCase):
    def test_generated_typos(self):
        # Generate mistakes independently of the term normalization code.
        for word,v in [('temperature','temperature'),('salinity','salinity'),('oxygen','doxy'),
                       ('chlorophyll','chlorophyll'),('nitrate','nitrate'),('pressure','pressure'),
                       ('backscatter','bbp700')]:
            for i in range(len(word)-1):
                for bad in (word[:i]+word[i+1:],word[:i]+word[i:i+2][::-1]+word[i+2:]):
                    q=f'What was the {bad} at 876.5 metres in BoB?'
                    plan=local(q,[])
                    self.assertTrue(plan and plan.tasks,q)
                    self.assertEqual((plan.tasks[0].variables,plan.tasks[0].depth),([v],876.5),q)
    def test_abbreviations(self):
        t,=local('Can I get the DO in AS at 1000 m?',[]).tasks
        self.assertEqual((t.variables,t.regions),(['doxy'],['Arabian Sea']))
        self.assertTrue(local('NO2 at 100 m',[]).message)
        self.assertEqual(normalize('What does oxygen do in the ocean?'),'what does oxygen do in the ocean')
    def test_variations(self):
        self.assertEqual(set(FIELDS),set(NAMES)-DIAGNOSTICS-SURFACE)
        failures=[]
        n=0
        for v,variants in FIELDS.items():
            for field in variants:
                for level,value,axis in LEVELS:
                    for phrase in PHRASES:
                        n+=1
                        q=phrase.format(v=field,z=level)
                        p=local(q,[])
                        if p and len(p.tasks)==1:
                            t=p.tasks[0]
                            if (t.variables==[v] and t.regions==['Arabian Sea'] and getattr(t,axis)==value
                                and t.statistic=='mean' and not t.conditions and not t.group_by):continue
                        failures.append((v,field,q,normalize(q)))
        print('Point questions',n,'failures',len(failures),flush=True)
        if failures:
            print('Affected aliases',sorted(set(f[1] for f in failures)))
            self.fail(str(failures[:3]))
    def test_context(self):
        for v,variants in FIELDS.items():
            prior=local(f'Compare median {variants[0]} in both seas at 25 m in 2024',[])
            history=[dict(plan=prior.model_dump(exclude_defaults=True))]
            for level,value,axis in LEVELS:
                t,=local(f'What about at {level}?',history).tasks
                self.assertEqual((t.variables,t.statistic,t.start,t.group_by,getattr(t,axis)),([v],'median','2024-01-01',['region'],value))
                self.assertIsNone(t.pressure if axis=='depth' else t.depth)
    def test_boundaries(self):
        for field in ['temperature','oxygen','nitrate','salinity','ph','chlorophyll']:
            for level in ['-1 m','−25 dbar','2000.1 m','2500dbar','100 feet','200 km','1,05 m','1050']:
                p=local(f'{field} at {level}',[])
                self.assertTrue(p and p.message,(field,level))
        for field in ['SST','thermocline depth','mixed layer depth','pycnocline','halocline','heat content','nitrite']:
            self.assertTrue(local(f'{field} at 250 m',[]).message,field)
    def test_wrong_model_limit(self):
        bot=Mock(surface_window=10)
        bot.generate.return_value.text='{"message":"Depth exceeds the supported 0-2000 dbar range or limitation."}'
        plan=make_plan(bot,'Find the season with peak nitrate at 1050 meteres',[],'',enforce_units)
        self.assertNotIn('exceeds',plan.message)
        bot.generate.return_value.text='{"tasks":[{"variables":["nitrate"],"depth":50}]}'
        plan=make_plan(bot,'Find the season with peak nitrate at 1050 meteres',[],'',enforce_units)
        self.assertFalse(plan.tasks)
    def test_missing_unit(self):
        for q in ['oxygen at 1050','oxygen at depth of 1050','salinity at the depth of 1050']:
            p=local(q,[])
            h=[dict(question=q,plan=p.model_dump(exclude_defaults=True))]
            self.assertEqual(make_plan(None,'metres',h,'',None).tasks[0].depth,1050)
