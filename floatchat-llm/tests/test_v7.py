"""Additional V7 invariants on real calculations and reference passages."""
import unittest
from types import SimpleNamespace
from assistant_engine import answer
from conversation_engine import Conversation
from response_plan import style,attached_plan
from response_writer import scientific
from analytics import Plan
import qc_policy

class Responses(unittest.TestCase):
    def setUp(self):
        token=qc_policy.adjusted.set(True)
        self.addCleanup(qc_policy.adjusted.reset,token)
        self.bot=SimpleNamespace(conversation=Conversation(),offline=True,calls=0)
    def ask(self,q):return answer(self.bot,q)
    def test_causal_direction(self):
        from rag import reversed_link
        source = "This seasonality primarily arises from the vertical displacement of the OMZ forced by wind."
        self.assertTrue(reversed_link("Winds force vertical displacement of the OMZ, which primarily arises from seasonal concentration variability.", source))
        self.assertFalse(reversed_link("Vertical displacement causes seasonal oxygen variability.", source))
        self.assertTrue(reversed_link("Stratification causes rainfall.", "Stratification results from rainfall."))
        self.assertFalse(reversed_link("Rainfall leads to stratification.", "Stratification results from rainfall."))

    def test_scope(self):
        q='Why is the Bay of Bengal warmer than the Arabian Sea'
        for suffix in (' in winter',' in 2008',' at depth',' without observations',' during monsoon',' offshore',' briefly'):
            self.assertFalse(attached_plan(q+suffix,[],Plan(science=q))[1])
    def test_observation(self):
        r=self.ask('Why is the Bay of Bengal generally warmer than the Arabian Sea despite receiving more rainfall?')
        self.assertTrue(r['presentation']['illustrative'])
        self.assertEqual([x['count'] for x in r['result'][0]['outputs'][0]['rows']],[2557]*2)
        for s in ['before rounding','Surface observations','Scientific references','### 1.','2019–2025','NOAA OISST','cannot establish']:
            self.assertIn(s,r['answer'])
        self.assertEqual(r['calls'],0)
    def test_context(self):
        self.ask('Compare oxygen in both seas at 200 m')
        self.ask('Why is there a difference?')
        r=self.ask('What about salinity?')
        self.assertEqual(r['result'][0]['plan']['variables'],['salinity'])
        r=self.ask('During the southwest monsoon?')
        self.assertEqual(r['result'][0]['plan']['depth'],200)
        self.assertEqual(r['result'][0]['plan']['months'],[6,7,8,9])
        self.assertEqual(self.ask('Graph it')['result'],r['result'])
        self.assertFalse(self.ask('Explain ocean acidification')['result'])
        self.assertFalse(self.ask('Graph it')['result'])
    def test_provenance(self):
        policy=style('Explain in detail',Plan(science='science'))
        hit=dict(text='a real passage',source='research_papers/a.pdf',page=1,url='https://example.org',evidence=['invented'])
        self.assertFalse(scientific('Unverified. [1]',[hit],policy)[1])
        hit.update(evidence=['real passage'])
        text,refs=scientific('A. [1]\n\nA. [1]\n\nB. [2]',[hit,dict(hit,page=2)],policy)
        self.assertEqual(text.count('https://example.org'),1)
        self.assertEqual(text.count('A. [1]'),1)
        self.assertEqual(len(refs),2)
    def test_numeric(self):
        r=self.ask('Compare temperatures in both seas at 25 m')
        self.assertIn('| **Absolute difference** | **1.823** |',r['answer'])
        self.assertIn('28.919',r['answer'])
        self.assertIn('27.096',r['answer'])
        self.assertEqual(self.ask('Show the graph')['calls'],0)
    def test_no_invalid_layer(self):
        self.ask('Mean temperature at 10 dbar in Arabian Sea in 2018')
        r=self.ask('What about rainfall?')
        self.assertFalse(r['result'])
        self.assertIn('filter',r['answer'])
    def test_brief(self):
        r=self.ask('Compare salinity in both seas at 50 m, answer only')
        self.assertNotIn('| Region |',r['answer'])
        self.assertIn('50 ± 5 m',r['answer'])

