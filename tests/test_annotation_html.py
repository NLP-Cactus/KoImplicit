"""The shareable review form must preserve source text without exposing labels."""

import hashlib
import json
import unittest
from html.parser import HTMLParser
from pathlib import Path

from koimplicit.annotation import SHEET_FIELDS, sheet_row
from koimplicit.schema import load_dataset

ROOT = Path(__file__).resolve().parents[1]


class PayloadParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_payload = False
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self.in_payload = dict(attrs).get("id") == "review-data"

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_payload = False

    def handle_data(self, data):
        if self.in_payload:
            self.parts.append(data)


class AnnotationHTML(unittest.TestCase):
    def test_blind_questions_match_existing_sheets_and_mapping(self):
        page = (ROOT / "docs/batch2_annotation.html").read_text(encoding="utf-8")
        parser = PayloadParser()
        parser.feed(page)
        data = json.loads("".join(parser.parts))
        digest = data.pop("data_hash")
        self.assertEqual(digest, hashlib.sha256(
            json.dumps(data, ensure_ascii=False, sort_keys=True).encode()
        ).hexdigest())
        self.assertEqual(data["sheet_fields"], SHEET_FIELDS)
        source = ROOT / "datasets/batch2_v0"
        mapping = json.loads((source / "model_review/controlled_id_map.json").read_text())
        summary = json.loads((source / "model_review/review_summary.json").read_text())
        expected = {
            row["sample_id"] for row in summary["sets"]["controlled"]["per_sample"]
            if row["status"] in ("judges_disagree", "both_not_determinable")
            or row["sample_id"] == "D4-third_in_3p"
        }
        samples = {sample.sample_id: sample for sample in load_dataset(source)}
        self.assertEqual(len(data["items"]), 11)
        self.assertEqual({mapping[item["review_id"]] for item in data["items"]}, expected)
        for item in data["items"]:
            self.assertEqual(set(item), {"review_id", "candidates", "addressee_candidates", "local", "full"})
            sample = samples[mapping[item["review_id"]]]
            for condition in ("local", "full"):
                self.assertEqual(item[condition], sheet_row(sample, 0, item["review_id"], condition))
            self.assertEqual(item["candidates"], [
                {"id": person.entity_id, "name": person.name} for person in sample.record.participants
            ])
            active = [person.entity_id for person in sample.record.participants if person.in_dialogue]
            self.assertEqual(item["addressee_candidates"], active if len(active) >= 3 else [])
        for sample_id in samples:
            self.assertNotIn(sample_id, page)
        for forbidden in ("gold_referent_id", "author_rationale", "anchor_referent_id", "family_id", "validation_metadata"):
            self.assertNotIn(forbidden, page)


if __name__ == "__main__":
    unittest.main()
