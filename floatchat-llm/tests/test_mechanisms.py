import unittest,sqlite3
from contextlib import closing
from mechanism_check import complete,mechanisms,covered
from guide_live import questions
from rag import INDEX
class Mechanisms(unittest.TestCase):
    def test_reject_distraction(self):
        hits=[dict(text='Unrelated depth observation.',evidence=['Depth.'])]
        answer,gaps=complete(questions[-1],'Suboxia promotes intense denitrification. [1]\nOpen ocean oxygen minimum zones span 200 to 700 metres. [1]',hits)
        self.assertFalse(answer)
        self.assertEqual(len(gaps),2)
        self.assertNotIn('evidence',hits[0])
    def test_recovery(self):
        with closing(sqlite3.connect(INDEX)) as db:
            rows=db.execute("select source,body,url from docs where docs match 'microbial AND respiration AND ventilation' and page=1").fetchall()
        hits=[dict(source=s,text=b,url=u) for s,b,u in rows]
        answer,gaps=complete(questions[-1],'',hits)
        self.assertEqual(gaps,[])
        self.assertTrue(all(covered(answer,p) for p in mechanisms(questions[-1]).values()))
        self.assertIn('microbial respiration',answer)
    def test_noncausal(self):
        self.assertFalse(mechanisms('At what depths does the Arabian Sea oxygen minimum zone occur?'))

