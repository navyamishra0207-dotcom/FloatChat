from unittest import TestCase
from unittest.mock import patch
from planner import make_plan
from research import research
from rag import qualify_claim
from adjusted_ui import source_label
class ScienceReview(TestCase):
    def test_reference(self):
        history=[dict(question='What is a barrier layer?',plan={'science':'What is a barrier layer?'})]
        plan=make_plan(None,'How does it affect vertical mixing?',history,'',None)
        self.assertIn('barrier layer',plan.science)
        self.assertTrue(plan.science.startswith('How does it'))
        fresh=make_plan(None,'Why does seawater become saltier during evaporation?',history,'',None)
        self.assertNotIn('barrier layer',fresh.science)
    def test_scope(self):
        self.assertIn('levels can fall',qualify_claim('Oxygen levels fall at night.','Oxygen levels can fall overnight.'))
        self.assertEqual(qualify_claim('Rates may decrease.','Rates can decrease.'),'Rates may decrease.')
    def test_merge(self):
        source=dict(url='https://example.org/paper.pdf',source='library/paper.pdf',page=3)
        hits=[dict(source,text='A',evidence=['A']),dict(source,text='B',evidence=['B']),dict(source,text='C',evidence=['C'],page=4)]
        with patch('research.research_parts',return_value=('A. [1]\n\nB. [2]\n\nC. [3]',hits)):
            text,refs=research(None,'What is upwelling?')
        self.assertEqual(text,'A. B. [1]\n\nC. [2]')
        self.assertEqual(refs[0]['evidence'],['A','B'])
        self.assertEqual(refs[1]['page'],4)
    def test_readable_labels(self):
        label=source_label(dict(source='guidance/Daily-oxygen-cycle-summary.txt',url='https://www.usgs.gov/path'))
        self.assertIn('USGS',label)
        self.assertNotIn('.txt',label)
    def test_selection_cannot_add_claims(self):
        from research import select_explanation
        from types import SimpleNamespace
        from unittest.mock import Mock
        bot=Mock()
        hits=[dict(text='A reliable passage. Another verified passage.',source='a.pdf',url='https://example.org',evidence=['A reliable passage.','Another verified passage.'])]
        original='One finding. [1]\n\nSecond finding. [1]'
        for invalid in ['[0]','[1,99]','["Unverified"]','[true]','[2,2]','[]']:
            bot.generate.return_value=SimpleNamespace(text=invalid)
            self.assertEqual(select_explanation(bot,'why',original,hits),original)
        bot.generate.return_value=SimpleNamespace(text='[2]')
        self.assertEqual(select_explanation(bot,'why',original,hits),'Second finding. [1]')
    def test_citation_tracks_selected_note(self):
        from research import select_explanation
        from unittest.mock import Mock
        note='This reference contains five or more words.'
        hits=[dict(text='Some source.',source='a.pdf',url='https://example.org',evidence=['Some source.']),
              dict(text=note,source='b-summary.txt',url='https://example.edu')]
        bot=Mock()
        bot.generate.return_value.text='[2]'
        self.assertEqual(select_explanation(bot,'why','One finding. [1]',hits),note+' [2]')
        self.assertEqual(hits[1]['evidence'],[note])
        self.assertNotIn('evidence',hits[0])
