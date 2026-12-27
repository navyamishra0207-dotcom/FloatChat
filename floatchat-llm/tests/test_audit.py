"""Local regressions for the live question audit."""
import tempfile,sqlite3,unittest
from pathlib import Path
from unittest.mock import patch
from analytics import Task,Test
from assistant_engine import enforce_units
from research import clean_passage
import gemini_pacing
class TestAudit(unittest.TestCase):
    def test_layer(self):
        for unit,axis in [('m','depth_m'),('metres','depth_m'),('dbar','pressure')]:
            t=Task(variables=['temperature'],pressure=70,tolerance=5,conditions=[Test(variable='salinity',op='>',value=35)])
            enforce_units(t,'In the upper 70 '+unit+' for salinity above 35')
            self.assertIsNone(t.pressure)
            self.assertIsNone(t.depth)
            self.assertEqual([(x.variable,x.op,x.value) for x in t.conditions],[('salinity','>',35),(axis,'>=',0),(axis,'<=',70)])
    def test_center(self):
        t=Task(variables=['salinity'],depth=20)
        enforce_units(t,'At 20 m')
        self.assertEqual(t.depth,20)
    def test_strict(self):
        t=Task(variables=['nitrate'],conditions=[Test(variable='depth_m',op='>=',value=90)])
        enforce_units(t,'below 90 metres')
        self.assertEqual(t.conditions[0].op,'>')
    def test_bibliography(self):
        prose='The concentration of chlorophyll varies with environmental conditions. '*5
        self.assertEqual(clean_passage(prose+'Doe, J. C., Smith, B. and Carter, K. 2021. doi:1 doi:2'),prose.strip())
    def test_quota(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(gemini_pacing,'DB',Path(tmp)/'clock.db'),patch.object(gemini_pacing,'time') as clock:
            now=[123456.]
            clock.time.side_effect=lambda:now[0]
            clock.sleep.side_effect=lambda dt:now.__setitem__(0,now[0]+dt+0.00001)
            for i in range(30):gemini_pacing.wait_for_slot()
            with sqlite3.connect(gemini_pacing.DB) as db:
                rows=db.execute('select at from attempts order by at').fetchall()
            db.close()
            self.assertTrue(all(rows[i+12][0]-rows[i][0]>60 for i in range(18)))
if __name__=='__main__':unittest.main()
