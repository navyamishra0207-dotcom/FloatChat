import json
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace
from unittest.mock import patch

import argo_connector as argo


class Stub(BaseHTTPRequestHandler):
    seen = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        Stub.seen.append((self.path, self.headers['Authorization'], body))
        if body.get('start', '').startswith('2021'):
            status, out = 400, {'error': 'arabian_sea 2021 is not loaded'}
        else:
            status, out = 200, {'flagged_profiles': 7, 'total_profiles': 90, 'anomalies': [
                {'profile_id': '29_4_A', 'time': '2022-05-01T00:00:00', 'pres': 508.0, 'temp': None,
                 'psal': 18.048, 'flagged_levels': 12, 'score': 40.0}]}
        data = json.dumps(out).encode()
        self.send_response(status)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


class Bot:
    offline, calls = False, 0

    class types:
        GenerateContentConfig = dict

    def __init__(self, reply):
        self.reply = reply

    def generate(self, **kwargs):
        self.calls += 1
        if isinstance(self.reply, Exception):
            raise self.reply
        return SimpleNamespace(text=self.reply)


class ConnectorTest(unittest.TestCase):
    def setUp(self):
        server = HTTPServer(('127.0.0.1', 0), Stub)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        env = {'ARGO_API_URL': f'http://127.0.0.1:{server.server_port}', 'ARGO_API_TOKEN': 't'}
        patcher = patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        Stub.seen = []

    def test_anomaly_question_is_routed_with_area_and_year(self):
        reply = argo.answer('Find suspicious readings in the Arabian Sea in 2022')
        self.assertIn('18.048', reply['answer'])
        self.assertIn('unverified', reply['answer'])
        path, auth, body = Stub.seen[0]
        self.assertEqual((path, auth), ('/tools/find_anomalies', 'Bearer t'))
        self.assertEqual((body['area'], body['start'], body['end']),
                         ('arabian_sea', '2022-01-01', '2022-12-31'))

    def test_refusal_reason_reaches_the_user(self):
        reply = argo.answer('detect anomalies in the Arabian Sea in 2021')
        self.assertIn('not loaded', reply['answer'])

    def test_missing_area_or_year_asks_without_calling(self):
        self.assertIn('Name one sea', argo.answer('find anomalies')['answer'])
        self.assertEqual(Stub.seen, [])

    def test_floatchat_questions_are_left_alone(self):
        for question in ('Show annual anomalies of temperature in the Arabian Sea in 2022',
                         'Mean potential density anomaly at 100 dbar',
                         'What is the average salinity in the Bay of Bengal in 2022?'):
            self.assertIsNone(argo.answer(question), question)

    def test_off_without_configuration(self):
        with patch.dict(os.environ, {'ARGO_API_TOKEN': ''}):
            self.assertIsNone(argo.answer('find anomalies in the Arabian Sea in 2022'))

    def test_token_is_not_sent_over_plain_http_to_another_host(self):
        with patch.dict(os.environ, {'ARGO_API_URL': 'http://example.invalid'}):
            self.assertIn('https', argo.answer('find anomalies in the Arabian Sea in 2022')['answer'])

    QUESTION = 'Find suspicious readings in the Arabian Sea in 2022'

    def test_model_prose_is_shown_above_the_figures(self):
        bot = Bot('Profile 29_4_A reads 18.05 PSU at 508 dbar; 7 of 90 profiles were flagged.')
        reply = argo.answer(self.QUESTION, bot)
        self.assertTrue(reply['answer'].startswith('Profile 29_4_A'))
        self.assertIn('| 29_4_A |', reply['answer'])
        self.assertEqual(reply['calls'], 1)

    def test_invented_numbers_or_profiles_and_failures_fall_back_to_figures(self):
        for bad in ('The salinity was 31.5 PSU.', 'Profile 99_1_A is the worst.', 'About 80% are wrong.',
                    '', TimeoutError()):
            with self.assertLogs('argo_connector', 'WARNING'):
                reply = argo.answer(self.QUESTION, Bot(bad))
            self.assertTrue(reply['answer'].startswith('The rule detector flagged'), bad)

    def test_followup_uses_the_previous_evidence_only_after_a_live_answer(self):
        first = argo.answer(self.QUESTION)
        bot = Bot('It reads 18.048 PSU, far from usual sea water, possibly a sensor fault.')
        self.assertIsNone(argo.answer('Why is that one flagged?', bot))
        bot.previous_live = first['live']
        reply = argo.answer('Why is that one flagged?', bot)
        self.assertNotIn('|', reply['answer'])
        self.assertEqual(len(Stub.seen), 1)
        self.assertIsNone(argo.answer('Why is it saltier in 2023?', bot))


if __name__ == '__main__':
    unittest.main()
