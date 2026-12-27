import unittest
from planner import local
from mechanism_check import covered,mechanisms
from types import SimpleNamespace
from conversation_engine import Conversation
from assistant_engine import answer
from unittest.mock import patch
import qc_policy
class Review(unittest.TestCase):
    def setUp(self):
        self.token=qc_policy.adjusted.set(True)
        self.bot=SimpleNamespace(conversation=Conversation(),calls=0)
    def tearDown(self):
        qc_policy.adjusted.reset(self.token)
    def test_pressure(self):
        for unit in ['dbar 100','100 dbar']:
            task=local('what is the yearly temperature at '+unit,[]).tasks[0]
            self.assertEqual((task.pressure,task.group_by),(100,['region','year']))
    def test_clarify(self):
        answer(self.bot,'Compare salinity in both seas at 50 m in 2024')
        self.assertIn('metres',answer(self.bot,'And at 100?')['answer'])
        task=answer(self.bot,'metres')['result'][0]['plan']
        self.assertEqual((task['depth'],task['variables'],task['start']),(100,['salinity'],'2024-01-01'))
    def test_fresh(self):
        answer(self.bot,'Mean temperature in the Arabian Sea at 100 m in 2020')
        t=answer(self.bot,'Compare mean temperature and salinity in both seas in 2023')['result'][0]['plan']
        self.assertFalse(t.get('depth'))
        self.assertFalse(t['regions'])
    def test_no_false_supply(self):
        p=mechanisms('How does circulation affect oxygen?')['oxygen supply by circulation']
        self.assertFalse(covered('Respiration consumes oxygen during decomposition of organic matter transported from the surface.',p))
    def test_limit(self):
        from llm_engine import FloatChat
        err=RuntimeError('limit')
        err.code=429
        with patch('gemini_pacing.wait_for_slot'),patch('llm_engine.time.sleep') as sleep:
            from unittest.mock import Mock
            client=Mock()
            client.models.generate_content.side_effect=err
            with self.assertRaises(RuntimeError):FloatChat.generate(SimpleNamespace(calls=0,model='test',client=client))
            sleep.assert_not_called()
