import unittest
from unittest.mock import patch
from llm_engine import Query,execute
from conversation_engine import Conversation
from build_knowledge_base import chunks
class Tests(unittest.TestCase):
    def test_inverse(self):
        q=Query(action='inverse_query',variable='temperature',target=0,value_tolerance=.1,depth=500)
        with patch('query_engine.inverse_query',return_value={}) as m:
            execute(q); m.assert_called_once_with('temperature',screened=True,target=0.,depth_min=495.,depth_max=505.,tolerance=.1)
    def test_invalid(self):
        for fields in [dict(action='correlation',pressure=100),dict(action='statistics',variable='temperature',depth_min=500,depth_max=100),dict(action='inverse_query',variable='temperature',target=0),dict(action='statistics',variable='temperature',year='2022'),dict(action='statistics',variable='temperature',unexpected=1)]:
            with self.assertRaises(ValueError): Query(**fields)
    def test_context(self):
        c=Conversation(); c.remember('temperature',{'action':'statistics','variable':'temperature'}); c.remember('?',{'action':'clarify'}); self.assertEqual(c.previous['query']['variable'],'temperature'); c.reset(); self.assertIsNone(c.previous)
    def test_chunks(self):
        self.assertEqual(list(chunks('a b c d e',3,1)),['a b c','c d e'])
    def test_knowledge(self):
        with patch('llm_engine.retrieve',return_value=[]) as search:
            self.assertEqual(execute(Query(action='knowledge',knowledge_question='What is Argo?')),{'sources':[]})
            search.assert_called_once_with('What is Argo?')
if __name__=='__main__': unittest.main()
