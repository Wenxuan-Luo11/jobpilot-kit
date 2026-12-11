"""Scoped Ashby application review and one-attempt activation.

Mappings, candidate data and attempt journals are caller-owned private inputs.
This adapter does not open applications, fill fields, or handle CAPTCHA.
"""
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from application_review import ContinueGate, review_snapshot


_SCAN = r"""
config => {
    const {url, selectors, title, fields, attachments} = config;
    const one = (parent, css) => {
        const matches = parent.querySelectorAll(css);
        if (matches.length !== 1) throw Error('Expected exactly one control: ' + css);
        return matches[0];
    };
    if (location.href !== url ||
        one(document, selectors.title).innerText.trim() !== title)
        throw Error('Ashby posting identity changed');
    const root = one(document, selectors.root);
    if (!root.checkVisibility()) throw Error('Application form is not visible');
    const button = one(root, 'button.ashby-application-form-submit-button');
    if (button.type !== 'submit' || button.innerText.trim() !== selectors.buttonLabel ||
        button.disabled || !button.checkVisibility())
        throw Error('Ashby submit control changed or is unavailable');
    const answers = {}, files = {}, mapped = new Set();
    function map(css) {
        const el = one(root, css);
        if (mapped.has(el)) throw Error('Duplicate control mapping');
        mapped.add(el);
        return el;
    }
    for (const [key, spec] of Object.entries(fields)) {
        const el = map(spec.selector);
        if (!el.checkVisibility() || el.disabled) throw Error('Field unavailable: ' + key);
        if (spec.kind === 'pressed') {
            if (!(el instanceof HTMLButtonElement) ||
                !['true','false'].includes(el.getAttribute('aria-pressed')))
                throw Error('Invalid choice control: ' + key);
            answers[key] = el.getAttribute('aria-pressed') === 'true';
        } else if (spec.kind === 'checked') {
            if (el.type !== 'checkbox' && el.type !== 'radio') throw Error('Invalid checkbox');
            answers[key] = el.checked;
        } else {
            if (!(el instanceof HTMLInputElement || el instanceof HTMLTextAreaElement ||
                  el instanceof HTMLSelectElement) ||
                ['file','password','radio','checkbox','hidden'].includes(el.type) ||
                el.getAttribute('aria-expanded') === 'true')
                throw Error('Invalid or open field: ' + key);
            answers[key] = el.value;
        }
    }
    for (const [key, css] of Object.entries(attachments)) {
        const el = map(css);
        if (el.type !== 'file' || el.disabled || el.files.length > 1)
            throw Error('Invalid attachment control: ' + key);
        files[key] = el.files[0] || null;
    }
    for (const el of root.querySelectorAll('input,textarea,select,button[aria-pressed]')) {
        if (mapped.has(el) || el.disabled || el.type === 'hidden') continue;
        if (el.type === 'file') {
            if (el.files.length) throw Error('Unreviewed browser attachment');
            continue;
        }
        if (el.checkVisibility() && el.getClientRects().length)
            throw Error('Unmapped visible application field');
    }
    return {answers, files, button, root, nodes: [...mapped]};
}
"""


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()


class AshbyContinue:
    """Map one live Ashby form; only activate after approving review()['sha256']."""

    def __init__(self, page, *, mode, inventory, destination, title, root_selector,
                 title_selector, fields, attachments, staged, receipt_selector,
                 receipt_text, attempt_path=None, button_label="Submit Application"):
        parts = urlsplit(destination)
        match = re.fullmatch(r"/[^/]+/([0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12})/application/?",
                             parts.path)
        if (parts.scheme != "https" or parts.netloc != "jobs.ashbyhq.com" or not match
                or parts.fragment or parts.query or str(inventory["job_id"]) != match[1]):
            raise ValueError("Confirm the exact official Ashby application URL and posting ID")
        if set(fields) != {q["id"] for q in inventory["questions"]} or set(staged) - set(attachments):
            raise ValueError("Map every reviewed question and staged attachment")
        if any(spec["kind"] not in {"value", "checked", "pressed"} for spec in fields.values()):
            raise ValueError("Unsupported Ashby field kind")
        if not title or not receipt_selector or not receipt_text:
            raise ValueError("Expected title and receipt evidence are required")
        if mode == "approved_agent" and attempt_path is None:
            raise ValueError("Agent submission requires a stable private attempt journal")
        self._page = page
        self._gate = ContinueGate(mode)
        self._inventory = inventory
        self._staged = staged
        self._selector = receipt_selector
        self._receipt_text = receipt_text
        self._attempt_path = Path(attempt_path) if attempt_path is not None else None
        self._config = dict(url=destination, title=title, fields=fields, attachments=attachments,
                            selectors=dict(root=root_selector, title=title_selector,
                                           buttonLabel=button_label))

    def review(self):
        data = self._page.evaluate("""
        async config => {
            const scan = """ + _SCAN + """;
            const old = scan(config);
            const files = {};
            for (const [key, file] of Object.entries(old.files)) {
                if (!file) continue;
                const hash = await crypto.subtle.digest('SHA-256', await file.arrayBuffer());
                files[key] = {observed_name: file.name, digest: [...new Uint8Array(hash)]
                               .map(b => b.toString(16).padStart(2, '0')).join('')};
            }
            window.__resumeKitAshbyCapture = old;
            return {answers: old.answers, files};
        }
        """, self._config)
        observed = {}
        for key, file in data["files"].items():
            staged = self._staged.get(key)
            if not staged or staged["staged_sha256"] != file["digest"]:
                raise ValueError(f"Unreviewed or modified browser attachment: {key}")
            observed[key] = staged | {"observed_name": file["observed_name"]}
        result = review_snapshot(self._inventory, self._config["url"], data["answers"],
                                 observed, required_attachments=self._staged)
        snapshot = {"application": result["snapshot"], "control": self._config}
        return {"snapshot": snapshot, "sha256": _digest(snapshot)}

    def activate(self, approved_sha256=None):
        def click():
            # Exclusive create survives assistant/browser restart and fails closed.
            try:
                with self._attempt_path.open("x", encoding="utf-8") as journal:
                    journal.write(approved_sha256 + "\n")
            except FileExistsError as exc:
                raise ValueError("Submission already attempted; check the receipt") from exc
            self._page.evaluate("""
            config => {
                const scan = """ + _SCAN + """;
                const now = scan(config), old = window.__resumeKitAshbyCapture;
                if (!old || old.button !== now.button || old.root !== now.root ||
                    now.nodes.some((el,i) => el !== old.nodes[i]) ||
                    JSON.stringify(now.answers) !== JSON.stringify(old.answers) ||
                    Object.keys(now.files).some(key => now.files[key] !== old.files[key]))
                    throw Error('Ashby form changed after approval check');
                delete window.__resumeKitAshbyCapture;
                now.button.click();
            }
            """, self._config)
        if self._attempt_path is not None and self._attempt_path.exists():
            raise ValueError("Submission already attempted; check the receipt")
        return self._gate.activate(read_current_review=self.review,
                                   approved_sha256=approved_sha256, click=click)

    def receipt(self):
        actual = urlsplit(self._page.url)
        approved = urlsplit(self._config["url"])
        if (actual.scheme, actual.netloc) != (approved.scheme, approved.netloc):
            return None
        if not actual.path.rstrip("/").startswith(approved.path.rstrip("/") + "/") and (
                actual.path.rstrip("/") != approved.path.rstrip("/")):
            return None
        match = self._page.locator(self._selector)
        if match.count() == 1 and match.is_visible():
            text = match.inner_text()
            if self._receipt_text in text:
                return {"url": self._page.url, "text": text}
        return None
