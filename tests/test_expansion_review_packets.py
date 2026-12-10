"""Check disjoint assignment, blind packets, and protected source snapshots."""
import hashlib
import json
from pathlib import Path
import re
import unittest
import zipfile

from koimplicit.annotation import sheet_row
from koimplicit.schema import load_dataset

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'annotations/expansion600_v2_team3'


@unittest.skipUnless((OUT / 'assignment_manifest.json').exists(), 'Private review packets not generated')
class ExpansionReviewPackets(unittest.TestCase):
    def test_blind_balanced_packets_preserve_source_and_cover_followups(self):
        manifest = json.loads((OUT/'assignment_manifest.json').read_text())
        mapping = json.loads((OUT/'id_map.json').read_text())
        entities = json.loads((OUT/'entity_id_map.json').read_text())
        samples = {s.sample_id:s for s in load_dataset(ROOT/'datasets/expansion600_v2')}
        report = json.loads((ROOT/'results/analysis/expansion600_v2_review.json').read_text())
        expected = {r['sample_id'] for r in report['items'] if not r['review_pass']}
        seen = set(); scenarios = set(); pair_ids = set()
        for assignment in manifest['assignments']:
            page = (OUT/assignment['file']).read_text()
            data = json.loads(re.search(r'<script id="review-data" type="application/json">(.*?)</script>',page,re.S)[1])
            declared = data.pop('data_hash')
            self.assertEqual(declared,hashlib.sha256(json.dumps(data,ensure_ascii=False,sort_keys=True).encode()).hexdigest())
            self.assertEqual(len(data['items']),27)
            self.assertEqual(len(data['pairs']),2)
            ids = {mapping[item['review_id']] for item in data['items']}
            self.assertEqual(ids,set(assignment['sample_ids']))
            self.assertFalse(seen & ids); seen.update(ids)
            group = {samples[s].record.scenario_id for s in ids}
            self.assertFalse(scenarios & group); scenarios.update(group)
            for item in data['items']:
                self.assertEqual(set(item),{'review_id','candidates','addressee_candidates','local','full'})
                sample = samples[mapping[item['review_id']]]
                names = {p.entity_id:p.name for p in sample.record.participants}
                candidate_map = entities[item['review_id']]
                for candidate in item['candidates']:
                    self.assertEqual(candidate['name'],names[candidate_map[candidate['id']]])
                self.assertEqual({candidate_map[e] for e in item['addressee_candidates']},
                                 {p.entity_id for p in sample.record.participants if p.in_dialogue and p.entity_id!=sample.record.speaker_id})
                for phase in ['local','full']:
                    source = sheet_row(sample,0,item['review_id'],phase)
                    self.assertEqual(item[phase]['dialogue'],source['dialogue'])
                    for field in ['referent_id','ambiguity','naturalness_1to5','addressee_id','notes']:
                        self.assertEqual(item[phase][field],'')
            for pair in data['pairs']:
                self.assertIn(mapping[pair['review_a']],ids)
                self.assertIn(mapping[pair['review_b']],ids)
                self.assertNotIn(pair['pair_id'],pair_ids); pair_ids.add(pair['pair_id'])
            for sid in samples:self.assertNotIn(sid,page)
            for field in ['gold_referent_id','author_rationale','anchor_referent_id','validation_metadata','scenario_id']:
                self.assertNotIn(field,page)
        self.assertEqual(seen,expected)
        self.assertEqual(len(scenarios),54)
        self.assertEqual(len(pair_ids),6)
        for path,digest in manifest['source_sha256'].items():
            self.assertEqual(hashlib.sha256((ROOT/path).read_bytes()).hexdigest(),digest)
        with zipfile.ZipFile(OUT/'team_review.zip') as archive:
            self.assertEqual(set(archive.namelist()),{'index.html','reviewer_A.html','reviewer_B.html','reviewer_C.html'})
            for name in archive.namelist():self.assertEqual(archive.read(name),(OUT/name).read_bytes())


if __name__ == '__main__':
    unittest.main()
