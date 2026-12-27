"""V10 regression contracts. Offline only."""
from unittest import TestCase
from types import SimpleNamespace
from conversation_engine import Conversation
from assistant_engine import answer
from evidence_v10 import supplemental,notes,library,stamp,provenance
from pathlib import Path
import qc_policy,hashlib
class ResponseTests(TestCase):
    def setUp(self):
        self.addCleanup(qc_policy.adjusted.reset,qc_policy.adjusted.set(True))
        self.bot=SimpleNamespace(offline=True,calls=0,conversation=Conversation())
    def test_scope(self):
        self.assertFalse(answer(self.bot,'Mean temperature in the Baltic Sea at 132 m')['result'])
        self.assertFalse(answer(self.bot,'Mean salinity in 1860')['result'])
    def test_local_definitions(self):
        for q,word in [('a halocline','salinity'),('a pycnocline','density'),('the Somali Current','monsoon'),('a CTD sensor','conductivity')]:
            r=answer(self.bot,'What is '+q+'?')
            self.assertIn(word,r['answer'].lower())
            self.assertTrue(r['sources'])
            self.assertEqual(0,r['calls'])
    def test_no_leaks(self):
        a=answer(self.bot,'Compare oxygen in both seas at 100 m')
        other=SimpleNamespace(offline=True,calls=0,conversation=Conversation())
        self.assertFalse(answer(other,'Plot that')['result'])
        b=answer(self.bot,'Plot that')
        self.assertEqual(a['result'][0]['outputs'][0]['result_id'],b['result'][0]['outputs'][0]['result_id'])
        self.assertFalse(other.conversation.previous)
    def test_separate_evidence(self):
        docs,vectors,_=library(stamp())
        self.assertEqual(len(docs),len(vectors))
        for h in {d['source']:d for d in docs}.values():
            self.assertEqual(h['sha256'],hashlib.sha256((Path('knowledge_base')/h['source']).read_bytes()).hexdigest())
        h=dict(docs[0],spans=[dict(quote=docs[0]['text'][:40])])
        provenance(h)
        self.assertEqual(h['spans'][0]['kind'],'indexed passage')
        fake=dict(h,url='https://invalid.example',spans=[dict(quote=h['text'][:40])])
        provenance(fake)
        self.assertNotIn('kind',fake['spans'][0])
    def test_follow(self):
        answer(self.bot,'Mean temperature in the Bay of Bengal at 185 m')
        r=answer(self.bot,'Actually I meant pressure instead of depth')
        self.assertEqual(185,r['result'][0]['plan']['pressure'])
        self.assertNotIn('depth',r['result'][0]['plan'])
    def test_regional_evidence(self):
        r=answer(self.bot,'Why can the Bay of Bengal stay warmer than the Arabian Sea despite heavier rainfall? Explain the mechanisms and use observations where appropriate.')
        self.assertIn('upwelling',r['answer'].lower())
        self.assertNotIn('too little evidence to explain seasonal cooling',r['answer'])
        self.assertNotIn('explain Explain',r['answer'])
        self.assertTrue(r['sources'])
        self.assertTrue(any(h.get('spans') for h in r['sources']))
    def test_document_scope(self):
        self.assertFalse(notes('What is a fictional halocline on Mars?'))
    def test_mixed(self):
        r=answer(self.bot,'Compare salinity in both seas at 33 m and explain how freshwater affects the contrast')
        self.assertEqual(r['result'][0]['plan']['depth'],33)
        self.assertIn('dilut',r['answer'].lower())
        self.assertTrue(r['sources'])
