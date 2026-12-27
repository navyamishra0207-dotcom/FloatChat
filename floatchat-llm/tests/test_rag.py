import json
import unittest
from unittest.mock import Mock
from types import SimpleNamespace
from rag import explain, retrieve
from llm_engine import Query, execute, format_answer

class RetrievalTests(unittest.TestCase):
    def test_sources(self):
        self.assertTrue(any(h['url'] and h['page'] for h in retrieve('Bay of Bengal salinity')))
        self.assertTrue(any('argo.ucsd.edu' in h['url'] for h in retrieve('What is Argo?')))
        self.assertFalse(retrieve('zzxyzzy'))

    def test_citations(self):
        bot=Mock()
        quote='Argo collects data from the ocean with profiling floats.'
        hits=[{'text':quote}]
        fact=dict(claim='Argo uses profiling floats.',source=1,quote=quote)
        def reply(data):
            return SimpleNamespace(text=json.dumps(data))
        bot.generate.side_effect=[reply([fact,dict(fact,source=9),dict(fact,quote='This sentence was not in the source material.')]),reply([True])]
        answer=explain(bot,'question',hits)
        self.assertIn('floats. [1]',answer)
        self.assertIn('withheld',answer)
        self.assertEqual(hits[0]['evidence'],[quote])
        bot.generate.side_effect=[reply([fact]),reply([False])]
        self.assertNotIn(fact['claim'],explain(bot,'question',[{'text':quote}]))
        bot.generate.side_effect=RuntimeError()
        self.assertIn('could not verify',explain(bot,'question',hits))

    def test_multi(self):
        filters=dict(depth_min=100.,depth_max=200.,year=2022,conditions=[dict(variable='temperature',op='>',value=10.)])
        plan=Query(action='multi_statistics',variables=['temperature','salinity'],regions=['Arabian Sea','Bay of Bengal'],**filters)
        result=execute(plan)
        self.assertEqual(len(result['rows']),4)
        self.assertIn('Independent summaries',format_answer(plan,result))
        for row in result['rows']:
            single=execute(Query(action='statistics',variable=row['variable'],region=row['region'],**filters))
            self.assertEqual((row['mean'],row['count']),(single['mean'],single['count']))

    def test_reject_ambiguous(self):
        for fields in [dict(variables=['temperature']*2),dict(variables=['doxy'],region='Arabian Sea'),dict(variables=['salinity'],regions=['Atlantic']),dict(variables=['temperature'],depth=10.,depth_max=30.)]:
            with self.assertRaises(ValueError):
                Query(action='multi_statistics',**fields)

class ScientificChecks(unittest.TestCase):
    def test_clean(self):
        from research import clean_passage
        body='The freshwater input affects the upper ocean. '*6
        self.assertEqual(clean_passage(body+'REFERENCES A. Author. 2000.'),body.strip())
        self.assertFalse(clean_passage('References '+body))

    def test_retry(self):
        from unittest.mock import patch
        from research import research
        with patch('rag.retrieve',side_effect=[[dict(text='Vertical mixing changes the heat budget. '*6)],[dict(text='Upwelling shifts the depth of the thermocline. '*5)]] ) as query, patch('research.rank_passages',side_effect=lambda q,h:h), patch('rag.explain') as answer:
            def generate(bot,q,hits):
                if 'Upwelling' in hits[0]['text']:
                    hits[0]['evidence']=['Upwelling']
                    return 'Verified [1]'
                return 'No supported answer'
            answer.side_effect=generate
            self.assertEqual(research(None,'Bay of Bengal temperature')[0],'Verified [1]')
            self.assertNotEqual(query.call_args_list[0],query.call_args_list[1])

    def test_recover_explanation(self):
        from llm_engine import FloatChat
        from unittest.mock import patch
        bot=FloatChat.__new__(FloatChat)
        bot.conversation=Mock()
        bot.parse=Mock(return_value=Query(action='multi_statistics',variables=['temperature','salinity']))
        with patch('llm_engine.execute',return_value={'rows':[]}),patch('llm_engine.retrieve',return_value=[]),patch('llm_engine.research',return_value=('Context',[])) as search:
            r=bot.ask('Compare temperature and salinity and explain why they differ.')
            bot.parse.assert_called_once_with('Compare temperature and salinity')
            self.assertTrue(search.called)
            self.assertIn('Context',r['answer'])

class AuditRegressions(unittest.TestCase):
    def test_compare(self):
        q=Query(action='compare_regions',variables=['salinity'],regions=['Arabian Sea','Bay of Bengal'])
        self.assertEqual(q.variable,'salinity')
        with self.assertRaises(ValueError):
            Query(action='compare_regions',variable='temperature',regions=['Bay of Bengal'])

    def test_pdf_footer(self):
        from research import clean_passage
        body='Reliable observations from the oceanographic study. '*6
        self.assertEqual(clean_passage(body+'An unfinished statement Frontiers in Marine Science frontiersin.org 01'),body.strip())

    def test_focus(self):
        from research import research_queries
        result=research_queries('Show temperature and explain what a thermocline is. — temperature in Arabian Sea',False)
        self.assertIn('thermocline',result[0])
        self.assertNotIn('Arabian Sea',result[0])

    def test_uncertainty(self):
        from rag import qualify_claim
        self.assertIn('suggest',qualify_claim('Cooling increased.', 'We infer that cooling increased.'))
        self.assertEqual(qualify_claim('It may cool.', 'We infer that cooling increased.'),'It may cool.')

    def test_partial_coverage(self):
        from research import missing_processes
        self.assertEqual(missing_processes('solar heating and wind','Solar heating warms the surface.'),['wind'])
        self.assertFalse(missing_processes('solar heating and wind','Sunlight warms water, wind mixes it.'))
