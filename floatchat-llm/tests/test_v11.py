"""Offline release contracts. No credentials or network needed."""
from unittest import TestCase
from types import SimpleNamespace
from conversation_engine import Conversation
from assistant_engine import answer
import qc_policy
from dialogue_v11 import route
from synthesis_v11 import publication,diversify

class Acceptance(TestCase):
    def setUp(self):
        self.addCleanup(qc_policy.adjusted.reset,qc_policy.adjusted.set(True))
        self.bot=SimpleNamespace(offline=True,calls=0,conversation=Conversation())
    def ask(self,q):
        r=answer(self.bot,q)
        self.assertFalse(r.get('calls'))
        self.assertTrue(r['answer'])
        return r
    def test_definition_precedes_incidental_mention(self):
        result=self.ask("What do scientists mean by Ekman transport?")
        self.assertIn("Northern Hemisphere",result["answer"])
        self.assertIn("Southern Hemisphere",result["answer"])
        self.assertIn("repository.library.noaa.gov",result["answer"])
    def test_order_and_pressure(self):
        for v in ['temperature','salinity','oxygen']:
            p=route(f'Bay of Bengal, 1145 dbar — median {v}',[],10)
            self.assertEqual(p.tasks[0].pressure,1145)
            self.assertEqual(p.tasks[0].statistic,'median')
    def test_undo(self):
        initial=self.ask('Compare oxygen in both seas at 200 m')
        self.assertIn('ranking depends',initial['answer'])
        self.assertNotIn('higher**',initial['answer'])
        self.ask('Repeat at 720 dbar')
        self.ask('Now at 290 m')
        for utterance,field,value in [('Undo','pressure',720),('Undo the last change','depth',200)]:
            row=self.ask(utterance)['result'][0]
            self.assertEqual(row['plan'][field],value)
        self.assertNotIn('higher**',self.ask('Which one was higher?')['answer'])
    def test_distinct_sessions(self):
        self.ask('Compare salinity in both seas at 100 m')
        self.bot=SimpleNamespace(offline=True,calls=0,conversation=Conversation())
        self.assertFalse(self.ask('Restore the first comparison')['result'])
    def test_filters(self):
        for v in ['oxygen','chlorophyll','nitrate']:
            p=route(f'Mean {v} in Arabian Sea at 130 m where salinity is between 32 and 35',[],10)
            self.assertEqual([a.value for a in p.tasks[0].conditions],[32,35])
            self.assertEqual(p.tasks[0].depth,130)
    def test_range(self):
        for v in ['nitrate','oxygen','temperature']:
            p=route(f'At which pressure is {v} about 8 in the Arabian Sea?',[],10)
            self.assertEqual((p.tasks[0].target,p.tasks[0].output),(8,'pressure'))
    def test_wording(self):
        for v in ['oxygen','temperature','nitrate']:
            p=route(f'Contrast {v} across the two basins at 75 metres',[],10)
            self.assertEqual(p.tasks[0].depth,75)
            self.assertEqual(p.tasks[0].group_by,['region'])
    def test_misleading_regions(self):
        for region in ['Black Sea','Caribbean Sea','North Sea']:
            self.assertFalse(self.ask('Mean oxygen in the '+region+' at 55 m')['result'])
    def test_publication_identity(self):
        target=publication('https://doi.org/10.5194/os-17-1677-2021')
        for suffix in ['index.html','os-17-1677-2021.pdf','']:
            self.assertEqual(publication('https://os.copernicus.org/articles/17/1677/2021/'+suffix),target)
    def test_plain_terms(self):
        for term,needle in [('mixed layer','turbulence'),('nitracline','nitrate'),('ocean heat content','thermal')]:
            r=self.ask('In plain English, what is a '+term+'?')
            self.assertIn(needle,r['answer'].lower())
            self.assertTrue(r['sources'][0]['evidence'])
    def test_fragile_chart(self):
        from adjusted_ui import regional_chart
        import pandas as pd
        from analytics import region_name
        first=self.ask('Compare oxygen in both seas at 200 m')
        chart=self.ask('Can you chart this?')
        before=first['result'][0]['outputs'][0]
        after=chart['result'][0]['outputs'][0]
        self.assertEqual(before['result_id'],after['result_id'])
        df=pd.DataFrame(after['rows'])
        df.region=df.region.map(region_name)
        figure=regional_chart(df,'mean','oxygen')
        self.assertEqual({trace.x[0]:trace.y[0] for trace in figure.data},dict(zip(df.region,df['mean'])))

    def test_no_freeform_science(self):
        from synthesis_v11 import planner_message,retrieval_question
        for q in ['Can a satellite measure dissolved oxygen at 500 m?', 'Do rivers affect stratification?', 'How does evaporation change density?']:
            self.assertEqual(planner_message(q).science,q)
        self.assertFalse(planner_message('Calculate temperature at 300 m').tasks)
        for topic in ['alkalinity and buffering','surface wind and heating','salinity fronts and mixing']:
            q='What links '+topic+'? Give one reason the relationship might break down.'
            self.assertNotIn('break down',retrieval_question(q))
            self.assertNotIn('Arabian Sea oxygen balance',self.ask(q)['answer'])
    def test_relevance(self):
        for q,key in [('What is a water mass?','temperature'),('Does a missing value mean zero?','missing'),('What is a salinity front?','horizontal')]:
            r=self.ask(q)
            self.assertIn(key,r['answer'].lower())
            self.assertTrue(r['sources'])
