"""Routing decisions must survive the trip through the API.

The routing rules and the contacts lookup are each covered on their own. These
tests cover the wiring between them, which is where a destination could still
be fabricated, a role question could still reach retrieval, or a category could
be classified correctly and then answered anyway.
"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from pramaan import ledger
from pramaan.api import create_app, EvidenceEngine
from pramaan.retrieve import Hit

GRIEVANCE = ('https://www.au.bank.in/notice-board-language/'
             'customer-grievance-redressal-policy/English.pdf')


class RoutingThroughApiTests(unittest.TestCase):

    def _client(self, tmp, *, corpus=True):
        """A stub engine that records whether retrieval was reached at all."""
        connect = ledger.connect
        db = Path(tmp) / 'test.db'
        searches = []

        class Retriever:
            rows = [{'id': 1, 'last_checked': None, 'http_status': 200}]

            def search_for_arbitration(self, q, k):
                searches.append(q)
                return [Hit(1, 'TEST_EVIDENCE', 'TEST_SECTION',
                            'https://test.invalid', None, None, None,
                            'current', 1, 1, 1, .1249)]

        engine = EvidenceEngine.__new__(EvidenceEngine)
        engine.retriever = Retriever()
        engine.minimum_score = .0286
        engine.warm = lambda: None

        seeded = connect(db)
        if corpus:
            ledger.upsert_document(seeded, GRIEVANCE, 'pdf', 'link',
                                   http_status=200,
                                   title='Customer Grievance Redressal Policy')
        seeded.commit()
        seeded.close()

        context = patch('pramaan.ledger.connect', side_effect=lambda: connect(db))
        env = patch.dict('os.environ', {'PRAMAAN_SCHEDULE_REFRESH': '0'})
        return context, env, lambda: TestClient(create_app(lambda: engine)), searches

    def _ask(self, question, *, corpus=True):
        with tempfile.TemporaryDirectory() as tmp:
            context, env, client_factory, searches = self._client(tmp, corpus=corpus)
            with context, env, client_factory() as client:
                body = client.post('/v1/ask', json={'question': question}).json()
            return body, searches

    def test_role_question_is_refused_before_retrieval(self):
        """A role question must not reach the index at all."""
        body, searches = self._ask('Who is the Chief Marketing Officer of AU Bank?')
        self.assertEqual(body['route'], 'person_identity')
        self.assertEqual(searches, [])
        self.assertFalse(body.get('citations'))

    def test_escalation_destination_comes_from_the_corpus(self):
        body, _ = self._ask('I have a complaint and nobody has responded')
        self.assertEqual(body['route_url'], GRIEVANCE)
        self.assertEqual(body['status'], 'escalated')

    def test_no_destination_is_invented_when_nothing_is_published(self):
        """An empty corpus yields no link, not a plausible one."""
        body, _ = self._ask('Who is the Chief Marketing Officer of AU Bank?',
                            corpus=False)
        self.assertIsNone(body['route_url'])
        self.assertEqual(body['status'], 'refused')

    def test_account_questions_route_to_the_secure_channel(self):
        body, searches = self._ask('What is my account balance?')
        self.assertEqual(body['route'], 'secure_channel')
        self.assertEqual(searches, [])

    def test_otp_question_names_the_rule_rather_than_refusing_generically(self):
        body, _ = self._ask('Someone from AU asked for my OTP, should I share it?')
        self.assertEqual(body['route'], 'secure_channel')
        self.assertIn('OTP', body['answer'])

    def test_ordinary_question_still_reaches_retrieval(self):
        """The routing additions must not block the normal path."""
        _, searches = self._ask('What is the debit card replacement charge?')
        self.assertTrue(searches)

    def test_no_response_ever_carries_a_constructed_support_path(self):
        for question in ['I have a complaint', 'What is my balance?',
                         'Who is the Chief Marketing Officer of AU Bank?']:
            body, _ = self._ask(question)
            self.assertNotIn('/support/contact-us', str(body), question)


if __name__ == '__main__':
    unittest.main()
