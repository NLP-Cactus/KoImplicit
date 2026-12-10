"""Reject incomplete or mismatched human submissions before reporting them."""
import copy
import importlib.util
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('intake', ROOT/'scripts/collect_expansion_reviews.py')
INTAKE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(INTAKE)
SUBMISSION = ROOT/'review_임동건_faf5d71d_complete.json'


@unittest.skipUnless(SUBMISSION.exists(), 'Private human submission not available')
class ExpansionReviewIntake(unittest.TestCase):
    def test_valid_completion_and_rejection_of_bad_packets(self):
        data = json.loads(SUBMISSION.read_text())
        page = (ROOT/'annotations/expansion600_v2_team3/reviewer_A.html').read_text()
        packet = json.loads(re.search(r'<script id="review-data" type="application/json">(.*?)</script>', page, re.S)[1])
        INTAKE.validate_submission(data, packet)
        rid = packet['items'][0]['review_id']
        for problem in ['hash', 'missing_item', 'wrong_person', 'incomplete', 'stage_order', 'missing_pair']:
            bad = copy.deepcopy(data)
            if problem == 'hash': bad['data_hash'] = 'different'
            elif problem == 'missing_item': del bad['answers']['full'][rid]
            elif problem == 'wrong_person':
                bad['answers']['full'][rid].update(ambiguity='unambiguous', referent_id='E999')
            elif problem == 'incomplete': bad['review_complete'] = False
            elif problem == 'stage_order': bad['full_started_at'] = bad['started_at']
            elif problem == 'missing_pair': bad['pair_answers'].pop(next(iter(bad['pair_answers'])))
            with self.subTest(problem=problem), self.assertRaises(AssertionError):
                INTAKE.validate_submission(bad, packet)
        self.assertEqual(data, json.loads(SUBMISSION.read_text()))


if __name__ == '__main__':
    unittest.main()
