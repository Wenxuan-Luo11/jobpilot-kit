import hashlib
from pathlib import Path
import tempfile
import unittest

from application_questions import inventory
from application_review import review_snapshot


class ApplicationReviewTests(unittest.TestCase):
    def setUp(self):
        self.inventory = dict(source_url="https://example.com/jobs/123", job_id="123",
                              coverage="complete_observed_path", questions=[
                                  dict(id="start", required=True, draft_answer="January"),
                                  dict(id="website", required=False, draft_answer=None)])
        self.destination = "https://example.com/apply/123"

    def test_unknown_required_answer_and_changed_readback_block_review(self):
        with self.assertRaisesRegex(ValueError, "readback differs"):
            review_snapshot(self.inventory, self.destination, {"start": "March"}, {})
        self.inventory["questions"][0]["draft_answer"] = None
        with self.assertRaisesRegex(ValueError, "Required answer"):
            review_snapshot(self.inventory, self.destination, {}, {})

    def test_approval_fingerprint_changes_with_answers_destination_and_attachment(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "Resume.pdf"
            path.write_bytes(b"first version")
            file = dict(path=path, observed_name=path.name,
                        staged_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            attachments = {"resume": file}
            original = review_snapshot(self.inventory, self.destination, {"start": "January"}, attachments)
            moved = review_snapshot(self.inventory, self.destination + "/review", {"start": "January"}, attachments)
            self.assertNotEqual(original["sha256"], moved["sha256"])
            self.inventory["questions"][0]["draft_answer"] = "February"
            changed = review_snapshot(self.inventory, self.destination, {"start": "February"}, attachments)
            self.assertNotEqual(original["sha256"], changed["sha256"])
            path.write_bytes(b"replaced file under same filename")
            with self.assertRaisesRegex(ValueError, "Attachment differs"):
                review_snapshot(self.inventory, self.destination, {"start": "February"}, attachments)

    def test_login_pause_from_inventory_blocks_review(self):
        paused = inventory(dict(source_url=self.inventory["source_url"], job_id="123",
                                captured_at="2026-12-10T00:00:00Z", review_reached=False,
                                blocker="needs_login", pages=[dict(id="login", observed=True),
                                                               dict(id="review", observed=False)]))
        with self.assertRaisesRegex(ValueError, "finish observing"):
            review_snapshot(paused, self.destination, {}, {})

    def test_unknown_field_and_missing_upload_block_review(self):
        with self.assertRaisesRegex(ValueError, "unknown fields"):
            review_snapshot(self.inventory, self.destination, {"start": "January", "extra": "Yes"}, {})
        with self.assertRaisesRegex(ValueError, "Required attachments missing"):
            review_snapshot(self.inventory, self.destination, {"start": "January"}, {},
                            required_attachments={"resume"})
