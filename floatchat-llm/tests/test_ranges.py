import unittest
from planner import local
from streamlit.testing.v1 import AppTest
import duckdb
Q='what are the depths in bay of bengal where the temperature is between 10-20 degrees'
class Ranges(unittest.TestCase):
    def test_forms(self):
        for interval in ['10-20 degrees','10 °C and 20 °C','10 to 20','10–20 °C','10.0 and 20.0 degrees Celsius']:
            task=local(Q.replace('10-20 degrees',interval)+' in 2024',[]).tasks[0]
            self.assertEqual(task.bounds,(10,20))
            self.assertEqual(task.start,'2024-01-01')
        self.assertEqual(local(Q.replace('depths','pressures'),[]).tasks[0].output,'pressure')
        self.assertTrue(local(Q.replace('10-20','20-10'),[]).message)
        self.assertEqual(local('At what depth is temperature 15 degrees?',[]).tasks[0].target,15)
    def test_range(self):
        a=AppTest.from_file('../app.py',default_timeout=120).run()
        a.chat_input[0].set_value(Q).run()
        self.assertFalse(a.exception or a.error)
        r=a.session_state.messages[-1]['response']
        print(r['answer'],flush=True)
        self.assertEqual(r['calls'],0)
        self.assertEqual(len(a.get('plotly_chart')),1)
        out=r['result'][0]['outputs'][0]
        row=out['rows'][0]
        expected=duckdb.sql("""select count(*),min(depth_m),max(depth_m),median(depth_m),quantile_cont(depth_m,.25),quantile_cont(depth_m,.75)
        from 'Data/processed/adjusted/prof_checked.parquet'
        where region='BAY_OF_BENGAL' and temperature>=10 and temperature<=20
        and time_qc=1 and pressure_qc=1 and position_qc=1 and temperature_qc=1 and temperature_spike<>1""").fetchall()[0]
        print(expected,flush=True)
        for k,x in zip(['count','minimum','maximum','median','p25','p75'],expected):self.assertAlmostEqual(row[k],x,places=4)
        self.assertEqual(sum(b['count'] for b in out['histogram']),row['count'])

