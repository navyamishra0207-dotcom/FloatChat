import unittest
from types import SimpleNamespace
from unittest.mock import patch
from assistant_engine import answer,rewrite_followup
from adjusted_ui import level_chart
from conversation_engine import Conversation
from planner import local,make_plan

class MixedReview(unittest.TestCase):
    def test_definition_vs_mean(self):
        for q in ['What does ocean acidification mean?', 'What is acidification and does it mean seawater is acidic?']:
            self.assertEqual(make_plan(None,q,[],'',None).science,q)
        self.assertEqual(make_plan(None,'Mean oxygen at 50 m',[],'',None).tasks[0].statistic,'mean')

    def test_pair_vs_band(self):
        for levels in ('200 and 500 m','200 m and 500 metres','200 vs 500 meteres'):
            tasks=local('Compare oxygen in both seas at '+levels,[]).tasks
            self.assertEqual([t.depth for t in tasks],[200,500])
            self.assertTrue(all(t.variables==['doxy'] and t.group_by==['region'] for t in tasks))
        band=local('Compare oxygen in both seas between 200 and 500 m',[]).tasks
        self.assertEqual(len(band),1)
        self.assertEqual([c.value for c in band[0].conditions],[200,500])
    def test_graph(self):
        bot=SimpleNamespace(conversation=Conversation(),calls=0)
        r=answer(bot,'Compare oxygen at 200 and 500 metres in both seas')
        fig=level_chart(r['result'])
        self.assertEqual(len(fig.data),2)
        for trace in fig.data:
            self.assertEqual(list(trace.x),['200 ± 5 m','500 ± 5 m'])
            self.assertEqual([round(v,3) for v in trace.y],{'Arabian Sea':[9.508,12.139],'Bay of Bengal':[7.531,10.894]}[trace.name])
        r['result'][1]['plan']['start']='2021-01-01'
        self.assertIsNone(level_chart(r['result']))
    def test_offline(self):
        bot=SimpleNamespace(conversation=Conversation(),calls=0)
        with patch('assistant_engine.plan_question',side_effect=ConnectionError()):
            r=answer(bot,'Which location has the most floats?')
            self.assertIn('Gemini is unavailable',r['answer'])
            self.assertFalse(r['result'])
        with patch('research.research',return_value=('Gemini could not verify the answer.',[])):
            r=answer(bot,'Compare oxygen in both seas at 200 m and explain vertical mixing')
            self.assertIn('9.508',r['answer'])
            self.assertIn('retry',r['answer'])
            self.assertFalse(getattr(bot,'responses',{}))
    def test_followups(self):
        self.assertTrue(rewrite_followup('explain that in simpler terms'))
        self.assertFalse(rewrite_followup('explain ocean acidification briefly'))
        h=[dict(question='What is an oceanic barrier layer?',plan={'science':'What is an oceanic barrier layer?'})]
        for q in ('How does it affect mixing?', 'Can it break down?'):
            p=make_plan(None,q,h,'',None)
            self.assertIn('barrier layer',p.science)
            h.append(dict(question=q,plan=p.model_dump(exclude_defaults=True)))
