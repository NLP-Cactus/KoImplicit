"""Verify balancing preserves source semantics and complete pair references."""
from collections import Counter
import importlib.util
import json
from pathlib import Path
import unittest

from koimplicit.schema import load_dataset
from koimplicit.variations import pair_manifest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('balance_expansion', ROOT/'scripts/balance_expansion.py')
BALANCE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BALANCE)
OUT = ROOT/'datasets/expansion420_balanced_v1'


@unittest.skipUnless((OUT/'selection_manifest.json').exists(), 'Balanced dataset not generated')
class ExpansionBalance(unittest.TestCase):
    def test_selection_balance_reproducibility_and_preservation(self):
        manifest = json.loads((OUT/'selection_manifest.json').read_text())
        decisions = {r['sample_id']:r for r in manifest['items']}
        self.assertEqual(len(decisions),600)
        self.assertEqual(Counter(r['status'] for r in decisions.values()),
                         {'selected':420,'quality_excluded':42,'balance_reserve':129,'ambiguity_control_separate':9})
        source = {s.sample_id:s for s in load_dataset(ROOT/'datasets/expansion600_v2')}
        samples = load_dataset(OUT)
        selected = {s.sample_id for s in samples}
        self.assertEqual(selected,{sid for sid,r in decisions.items() if r['status']=='selected'})
        self.assertEqual(Counter(s.record.scenario_id[:2] for s in samples),{g:84 for g in ['XA','XB','XC','XD','XN']})
        for group,variants in BALANCE.VARIANTS.items():
            self.assertEqual(Counter(s.record.variant for s in samples if s.record.scenario_id.startswith(group)),
                             {v:84//len(variants) for v in variants})
        for s in samples:
            orig = source[s.sample_id]
            self.assertEqual(s.record.model_dump(exclude={'version','pair_ids'}),orig.record.model_dump(exclude={'version','pair_ids'}))
            self.assertEqual(s.label.model_dump(exclude={'validation_metadata'}),orig.label.model_dump(exclude={'validation_metadata'}))
            meta = s.label.validation_metadata.copy(); meta.pop('balanced_selection')
            self.assertEqual(meta,orig.label.validation_metadata)
            self.assertEqual(s.label.annotation_status,'candidate')
            self.assertIsNotNone(s.label.gold_referent_id)
        pairs = pair_manifest(samples)
        self.assertFalse(pairs['problems'])
        self.assertEqual(pairs['n_pairs'],212)
        self.assertEqual(pairs['n_compound'],4)
        for pair in pairs['pairs']: self.assertLessEqual({pair['a'],pair['b']},selected)
        for path,digest in manifest['source_sha256'].items():self.assertEqual(BALANCE.sha(ROOT/path),digest)
        review = json.loads((ROOT/'results/analysis/expansion600_v2_review.json').read_text())
        excluded = {sid for sid,r in decisions.items() if r['status']=='quality_excluded'}
        source_pairs = json.loads((ROOT/'datasets/expansion600_v2/pairs.json').read_text())['pairs']
        repeated,_ = BALANCE.select_balanced(list(reversed(review['items'])),excluded,list(reversed(source_pairs)))
        self.assertEqual(repeated,selected)


if __name__=='__main__':
    unittest.main()
