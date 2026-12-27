from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace
import numpy as np
from sampling_review import summarize
from planner import make_plan
from science_language import clean,note_answer
from conversation_engine import Conversation
from assistant_engine import answer

class PriorityReview(TestCase):
    def test_science_spellings(self):
        n=0
        for term in ('upwelling','stratification','photosynthesis','acidification','hypoxia','respiration','chlorophyll','circulation','buoyancy','evaporation','phytoplankton','fluorescence'):
            for i in range(1,len(term)-1):
                for mistake in (term[:i]+term[i+1:],term[:i]+term[i:i+2][::-1]+term[i+2:]):
                    for template in ('Explain {}','Could you walk me through {}?', 'What causes {}?'):
                        p=make_plan(None,template.format(mistake),[],'',None)
                        self.assertIn(term,p.science.lower(),mistake)
                        n+=1
        print('Theory routing cases',n,flush=True)
    def test_antecedents(self):
        for topic in ['coastal upwelling','ocean acidification','thermal stratification']:
            history=[]
            for q in ['Explain '+topic,'How does it affect nutrients?', 'And what happens to phytoplanktn?', 'Why would that matter?']:
                p=make_plan(None,q,history,'',None)
                self.assertIn(topic,p.science)
                history.append(dict(question=q,plan={'science':p.science}))
            self.assertNotIn(topic,make_plan(None,'Explain Argo buoyancy',history,'',None).science)
    def test_offline(self):
        for term in ['upweling','ocean acidificaton','coastal hypoxia','thermal stratificaton','Argo buoyncy']:
            r=note_answer(clean('Explain '+term))
            self.assertTrue(r,term)
            self.assertIn('[1]',r[0])
            self.assertIn(r[1][0]['evidence'][0],r[1][0]['text'])
        self.assertFalse(note_answer('Do unicorns control water?'))
    def test_paired_clusters(self):
        # The two regions share floats, so the fixed shift should be recovered in every draw.
        x=[(r,p,1,p+shift) for r,shift in [('A',3),('B',0)] for p in range(12)]
        a=summarize(x)
        np.testing.assert_allclose(a['gap'],[3,3])
        self.assertEqual(summarize(x),a)
        sparse=summarize([('A',1,90,90),('A',2,10,100)])
        self.assertIsNone(sparse['regions']['A']['interval'])
        self.assertEqual(sparse['regions']['A']['float_mean'],5.5)
    def test_recall_and_uncertainty(self):
        p=make_plan(None,'Compare salinity at 80 m in both seas in 2020',[],'',None)
        h=[dict(question='Q',plan=p.model_dump(exclude_defaults=True))]
        h.append(dict(question='Why?',plan={'science':'Why is water salty?'}))
        self.assertEqual(make_plan(None,'Go back to the second question',h,'',None).science,'Why is water salty?')
        result=make_plan(None,'Revisit the first comparison for 2024',h,'',None)
        self.assertEqual(result.tasks[0].start,'2024-01-01')
        self.assertEqual(result.tasks[0].depth,80)
        self.assertTrue(make_plan(None,'Show 90% confidence intervals',h,'',None).message)
    def test_exploration(self):
        bot=SimpleNamespace(conversation=Conversation(),calls=0)
        for q in ('Where should I investigate low oxygen in both seas?', 'Which depth should I explore for high nitrate?'):
            r=answer(bot,q)
            self.assertIn('50 m bands',r['answer'])
            self.assertTrue(r['result'])
            self.assertEqual(r['calls'],0)
