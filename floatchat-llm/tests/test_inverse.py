import unittest
import pandas as pd
from inverse_analysis import check_levels
from visualization import create_chart
from query_engine import inverse_query

class SpikeReview(unittest.TestCase):
    def profile(self):
        return pd.DataFrame(dict(platform=1,cycle=2,time='2020-01-01',latitude=11.,longitude=70.,
            pressure=[738.,750.,764.],temperature=[10.215,14.926,10.023],temperature_qc=1))

    def test_original_order_irrelevant(self):
        checked=check_levels(self.profile().iloc[::-1],'temperature',True)
        self.assertEqual(checked.spike.tolist(),[True])
        self.assertEqual(checked.shallower.tolist(),[10.215])

    def test_not_a_spike(self):
        d=self.profile()
        d.temperature=[17.,14.,9.]
        self.assertFalse(check_levels(d,'temperature',True).spike.any())

    def test_no_cross_profile_or_unreliable_neighbors(self):
        for col,value in [('cycle',3),('pressure',700.),('temperature_qc',4),('pressure',750.)]:
            d=self.profile()
            d.loc[0,col]=value
            self.assertTrue(check_levels(d,'temperature',True).empty)

    def test_no_matches(self):
        result=inverse_query('temperature',90,.1,year=2022,region='Arabian Sea')
        self.assertEqual(result['count'],0)
        self.assertIsNone(create_chart(dict(query=dict(action='inverse_query'),result=result)))

    def test_salinity_and_pressure(self):
        result=inverse_query('salinity',35,.1,year=2021,region='Bay of Bengal',output='pressure')
        self.assertEqual(list(result['regions']),['BAY_OF_BENGAL'])
        self.assertEqual(result['count'],sum(b['count'] for b in result['histogram']))
        self.assertEqual(result['unit'],'decibar')
        chart=create_chart(dict(query=dict(action='inverse_query'),result=result))
        self.assertEqual(chart.layout.xaxis.title.text,'Pressure (dbar)')

