"""Build and validate a local review snapshot before an application handoff."""
import hashlib
import json
from pathlib import Path

from job_reader import validate_url


def review_snapshot(inventory, destination, observed_fields, attachments, *, required_attachments=()):
    """Compare final field readback and attachment identities with the proposed application."""
    validate_url(destination)
    if inventory["coverage"] != "complete_observed_path" or not inventory["job_id"]:
        raise ValueError("Confirm the posting and finish observing the application path")
    answers = {}
    seen = set()
    for question in inventory["questions"]:
        key = question["id"]
        if key in seen:
            raise ValueError(f"Duplicate field: {key}")
        seen.add(key)
        answer = question.get("draft_answer")
        if answer is None or answer == "" or answer == []:
            if question["required"]:
                raise ValueError(f"Required answer missing: {key}")
            if observed_fields.get(key) not in (None, "", []):
                raise ValueError(f"Unreviewed field value: {key}")
            continue
        if key not in observed_fields or observed_fields[key] != answer:
            raise ValueError(f"Field readback differs: {key}")
        answers[key] = answer
    if observed_fields.keys() - seen:
        raise ValueError("Readback includes unknown fields")

    missing = set(required_attachments) - attachments.keys()
    if missing:
        raise ValueError(f"Required attachments missing: {', '.join(sorted(missing))}")
    files = {}
    for key, attachment in attachments.items():
        path = Path(attachment["path"])
        sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
        if path.name != attachment["observed_name"] or sha256 != attachment["staged_sha256"]:
            raise ValueError(f"Attachment differs from staged version: {key}")
        files[key] = {"name": path.name, "sha256": sha256}

    snapshot = {"source_url": inventory["source_url"], "job_id": inventory["job_id"],
                "destination": destination, "answers": answers, "attachments": files}
    payload = json.dumps(snapshot, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return {"snapshot": snapshot, "sha256": hashlib.sha256(payload.encode("utf-8")).hexdigest()}


def require_approval(review, approved_sha256):
    """Reject approvals that do not match the freshly rebuilt review."""
    if not approved_sha256 or review["sha256"] != approved_sha256:
        raise ValueError("Current application requires approval")


class ContinueGate:
    """Single-attempt boundary for an adapter's potentially submitting action."""

    def __init__(self, mode):
        if mode not in {"user_submits", "approved_agent"}:
            raise ValueError("Unknown submission mode")
        self.mode = mode
        self.attempted = False

    def activate(self, *, read_current_review, approved_sha256, click):
        if self.mode == "user_submits":
            raise ValueError("Only the user may activate this control")
        if self.attempted:
            raise ValueError("Submission already attempted; check the receipt before any retry")
        require_approval(read_current_review(), approved_sha256)
        # Mark before the side effect: a dropped response is still an attempt.
        self.attempted = True
        return click()
