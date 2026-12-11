"""Read-only browser capture and a guarded browser submission adapter.

Accepts a Playwright Page supplied by the caller. No login, host UI tools,
real ATS presets, or raw browser action interface is included.
"""
import hashlib
import json

from application_review import ContinueGate, review_snapshot
from intake_workflow import resume


def capture_job(page, state, *, selectors, responsibilities, requirements):
    """Import from the actual URL and visible DOM of an existing job tab."""
    keys = ("title", "company", "location", "description")
    if set(selectors) != set(keys):
        raise ValueError("Provide selectors for visible title, company, location and JD.")
    evidence = page.evaluate("""
    selectors => {
        const result = {url: location.href};
        for (const [key, selector] of Object.entries(selectors)) {
            const matches = [...document.querySelectorAll(selector)].filter(
                el => el.checkVisibility() && el.getClientRects().length);
            if (matches.length !== 1) throw Error('Expected one visible ' + key);
            result[key] = matches[0].innerText.trim();
        }
        return result;
    }
    """, selectors)
    evidence.update(responsibilities=responsibilities, requirements=requirements)
    return resume(state, evidence, origin="browser")


# Capture all successful form controls as well as file identity, action and button.
# A final synchronous comparison in the same JS task as click catches changes
# after Python reviewed the asynchronous file hashes.
_SCAN = """
({formSelector, controlSelector}) => {
    const one = selector => {
        const nodes = document.querySelectorAll(selector);
        if (nodes.length !== 1) throw Error('Expected one match: ' + selector);
        return nodes[0];
    };
    const form = one(formSelector), control = one(controlSelector);
    if (!(form instanceof HTMLFormElement) || control.form !== form ||
        control.disabled || !control.getClientRects().length ||
        control.type !== 'submit' || form.method !== 'post' ||
        control.hasAttribute('formaction') || control.hasAttribute('formmethod') ||
        control.hasAttribute('formtarget') || form.target)
        throw Error('Unsupported or ambiguous submit control');
    return {form, control, url: location.href, action: form.action,
            entries: [...new FormData(form, control)]};
}
"""


class BrowserContinue:
    """The sole potentially submitting operation of this adapter."""

    def __init__(self, page, *, mode, inventory, destination, action,
                 form_selector, control_selector, staged, receipt_selector):
        if not receipt_selector:
            raise ValueError("Provide an independent receipt selector")
        self._page = page
        self._gate = ContinueGate(mode)
        self._inventory = inventory
        self._destination = destination
        self._action = action
        self._selectors = dict(formSelector=form_selector, controlSelector=control_selector)
        self._staged = staged
        self._receipt_selector = receipt_selector

    def _read(self):
        data = self._page.evaluate("""
        async ({selectors, destination, action, job}) => {
            const scan = """ + _SCAN + """;
            const current = scan(selectors);
            if (current.url !== destination || current.action !== action ||
                !current.entries.some(([k,v]) => k === 'job_id' && v === job))
                throw Error('Destination, action, or job changed');
            const fields = {}, files = {};
            for (const [key, value] of current.entries) {
                if (key === 'job_id') continue;
                if (Object.hasOwn(fields, key) || Object.hasOwn(files, key))
                    throw Error('Unsupported repeated form field: ' + key);
                if (typeof value === 'string') fields[key] = value;
                else if (value.name) {
                    const bytes = await crypto.subtle.digest('SHA-256', await value.arrayBuffer());
                    files[key] = {observed_name: value.name, actual_sha256:
                        [...new Uint8Array(bytes)].map(x => x.toString(16).padStart(2,'0')).join('')};
                }
            }
            window.__resumeKitCapture = current;
            return {fields, files};
        }
        """, dict(selectors=self._selectors, destination=self._destination,
                  action=self._action, job=str(self._inventory["job_id"])))
        attachments = {}
        for key, observed in data["files"].items():
            staged = self._staged.get(key)
            if not staged or staged["staged_sha256"] != observed["actual_sha256"]:
                raise ValueError(f"Unreviewed or modified browser attachment: {key}")
            attachments[key] = staged | {"observed_name": observed["observed_name"]}
        review = review_snapshot(self._inventory, self._destination, data["fields"],
                                 attachments, required_attachments=self._staged)
        # Bind the actual form action and selected control, not just the page URL.
        payload = dict(snapshot=review["snapshot"], action=self._action, selectors=self._selectors)
        return {"snapshot": payload, "sha256": hashlib.sha256(
            json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()}

    def review(self):
        return self._read()

    def activate(self, approved_sha256=None):
        def click():
            return self._page.evaluate("""
            selectors => {
                const scan = """ + _SCAN + """;
                const now = scan(selectors), old = window.__resumeKitCapture;
                if (!old || now.url !== old.url || now.action !== old.action ||
                    now.control !== old.control || now.form !== old.form ||
                    now.entries.length !== old.entries.length || now.entries.some(
                        ([key, value], i) => key !== old.entries[i][0] ||
                            value !== old.entries[i][1] &&
                            !(value instanceof File && old.entries[i][1] instanceof File &&
                              !value.name && !old.entries[i][1].name)))
                    throw Error('Form changed after approval check');
                delete window.__resumeKitCapture;
                now.control.click();
            }
            """, self._selectors)

        return self._gate.activate(read_current_review=self._read,
                                   approved_sha256=approved_sha256, click=click)

    def receipt(self):
        """Read a receipt on the open page without sending another request."""
        match = self._page.locator(self._receipt_selector)
        if match.count() == 1 and match.is_visible():
            return {"url": self._page.url, "text": match.inner_text()}
        return None


def main():
    """Import from an already-open browser without opening or closing tabs."""
    import argparse
    from pathlib import Path
    from playwright.sync_api import sync_playwright
    from job_reader import write_new

    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("--resume", required=True, type=Path)
    parser.add_argument("--capture", required=True, type=Path,
                        help="JSON with exact tab_url, selectors and visible excerpts")
    parser.add_argument("--local-port", required=True, type=int)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not 1 <= args.local_port <= 65535:
        parser.error("--local-port must be between 1 and 65535")
    state = json.loads(args.resume.read_text(encoding="utf-8-sig"))
    config = json.loads(args.capture.read_text(encoding="utf-8-sig"))
    with sync_playwright() as pw:
        browser = pw.chromium.connect_over_cdp(f"http://127.0.0.1:{args.local_port}")
        tabs = [page for context in browser.contexts for page in context.pages
                if page.url == config["tab_url"]]
        if len(tabs) != 1:
            parser.exit(2, "Open exactly one matching tab in the dedicated browser.\n")
        result = capture_job(tabs[0], state, selectors=config["selectors"],
                             responsibilities=config["responsibilities"],
                             requirements=config["requirements"])
        write_new(args.output, result)
    print(result["status"])


if __name__ == "__main__":
    main()
