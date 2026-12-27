import os,sys,subprocess,time,unittest,tempfile
from unittest.mock import patch
from pathlib import Path
from contextlib import closing
import gemini_pacing as gate
from evidence_plan import plan_evidence,unsupported_numbers

class Pacing(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p=patch.object(gate,'DB',Path(tmp.name)/'limits.db')
        p.start()
        self.addCleanup(p.stop)

    def test_shared(self):
        code="import gemini_pacing as g,sys; from pathlib import Path; g.DB=Path(sys.argv[1]); g.wait_for_slot(20)"
        jobs=[subprocess.Popen([sys.executable,'-c',code,str(gate.DB)],env={**os.environ,'PYTHONPATH':str(Path(gate.__file__).parent),'GEMINI_RPD':'10'}) for _ in range(3)]
        self.assertEqual([p.wait(timeout=35) for p in jobs],[0,0,0])
        with closing(gate.connect()) as db:
            times=[x[0] for x in db.execute('select at from attempts order by at')]
            self.assertEqual(len(times),3)
            self.assertTrue(all(b-a>=5.04 for a,b in zip(times,times[1:])))
            self.assertFalse(db.execute('select * from queue').fetchall())

    @patch.dict(os.environ,GEMINI_RPD='1',GEMINI_TPM='500')
    def test_pause(self):
        with self.assertRaises(gate.QuotaPause):gate.wait_for_slot(501)
        gate.wait_for_slot(200)
        self.assertTrue(gate.daily_exhausted())
        with self.assertRaisesRegex(gate.QuotaPause,'daily'):gate.wait_for_slot()

    def test_retry(self):
        exc=Exception('rate limit per minute')
        exc.code=429
        self.assertEqual([gate.backoff(exc,i) for i in range(3)],[6,12,24])
        exc.code=503
        self.assertEqual(gate.backoff(exc,2),8)
        exc=Exception('RequestsPerDay')
        exc.code=429
        self.assertIsNone(gate.backoff(exc,0))
        self.assertTrue(gate.daily_exhausted())

class Evidence(unittest.TestCase):
    def test_budget(self):
        self.assertEqual(plan_evidence('Explain oxygen in one sentence').claims,1)
        self.assertEqual(plan_evidence('Explain in detail how mixing varies').claims,12)
        self.assertEqual(len(plan_evidence('What is mixing and why does it matter?').topics),2)
        self.assertTrue(unsupported_numbers('15 m','15.2 m'))
        self.assertFalse(unsupported_numbers('2,300 m','2300 m'))


    def test_missing_side(self):
        from evidence_plan import comparison_gaps
        q='Explain the difference between sensor drift and a real change in seawater temperature.'
        self.assertEqual(len(comparison_gaps(q,'Sensor drift creates a bias.')),1)
        self.assertFalse(comparison_gaps(q,'Sensor drift affects the reading even at constant temperature.'))

    def test_followup_scope(self):
        from mechanism_check import mechanisms
        from science_language import conceptual
        q='How does ventilation affect it?\nPrevious question for context only: Why are respiration and circulation important for oxygen?'
        self.assertEqual(len(mechanisms(q)),1)
        self.assertTrue(conceptual('Describe Argo real-time sensor readings',[]))
        self.assertFalse(conceptual('Show real-time temperature readings at 100 m',[]))

    def test_gate_cache(self):
        from llm_engine import FloatChat
        from types import SimpleNamespace
        from unittest.mock import Mock
        fake=SimpleNamespace(calls=0,client=Mock(),model='unit')
        fake.client.models.generate_content.return_value=SimpleNamespace(text='verified')
        with patch('gemini_pacing.wait_for_slot',return_value=None) as admit:
            for i in range(2):
                self.assertEqual(FloatChat.generate(fake,contents='identical').text,'verified')
            self.assertEqual(admit.call_count,1)

    def test_surface(self):
        from analytics import Task
        from planner import local
        self.assertEqual(Task(variables=['rain'],end='2010-01-01').start,'2005-01-01')
        for v in ('oisst','rain','wind','latent','sensible','wind_u','wind_v'):
            with self.assertRaises(ValueError):Task(variables=[v],depth=20)
        self.assertEqual(local('Plot daily SST in Bay of Bengal in 2008',[]).tasks[0].group_by,['day'])

    def test_modal_scope(self):
        from rag import qualify_claim
        self.assertIn("can underestimate",qualify_claim("A sensor underestimates chlorophyll.","A fluorescence sensor can therefore underestimate chlorophyll."))
        self.assertIn("suggest",qualify_claim("Mixing was weak.","In this field study mixing appeared weak."))

    def test_stable_offline(self):
        from science_language import note_answer
        out=note_answer("Describe Argo real-time sensor readings")
        self.assertIn("automatic checks",out[0])
        out=note_answer("Explain the Bay of Bengal barrier layer")
        self.assertIn("mixed layer",out[0])

    def test_comparative(self):
        from evidence_plan import comparison_gaps
        q="Why is the upper layer cooler than the deep layer after a storm?"
        self.assertEqual(comparison_gaps(q,"The upper layer cooled."),["deep layer"])
