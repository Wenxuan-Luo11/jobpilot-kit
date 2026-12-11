"""Ashby-shaped UI fixture; all requests intercepted, no live submission."""
from hashlib import sha256
from pathlib import Path
import tempfile

from ashby_workflow import AshbyContinue
import test_browser_workflow

JOB = "12345678-1234-1234-1234-123456789abc"
DEST = f"https://jobs.ashbyhq.com/example-employer/{JOB}/application"
POST = "https://jobs.ashbyhq.com/example-employer/synthetic-submit"
HTML = """
<h1>Example Engineer</h1>
<section id="application">
<input id="name" value="Example Candidate">
<button id="yes" type="button" aria-pressed="true">Yes</button>
<input id="consent" type="checkbox">
<input id="resume" type="file"><input id="extra" type="file">
<button class="ashby-application-form-submit-button" type="submit">Submit Application</button>
</section>
<script>
document.querySelector('.ashby-application-form-submit-button').onclick = async () => {
    await fetch('/example-employer/synthetic-submit', {method:'POST'});
    document.querySelector('#application').remove();
    document.body.insertAdjacentHTML('beforeend','<section id="receipt">Success: Example receipt</section>');
};
</script>
"""


class AshbyBrowserTest(test_browser_workflow.BrowserTest):
    # Reuse setup, but run the inherited native-form and intake tests only once.
    test_linkedin_browser_import_and_wrong_id = None
    test_indeed_browser_import_and_wrong_id = None
    test_agent_continue_requires_current_approval_and_posts_once = None
    test_user_handoff_never_enables_agent_continue = None

    def _ashby(self, folder, mode="approved_agent", job=JOB):
        def route(r):
            if r.request.url == DEST:
                r.fulfill(content_type="text/html", body=HTML)
            elif r.request.url == POST and r.request.method == "POST":
                self.posts.append(r.request.url)
                r.fulfill(content_type="application/json", body="{}")
            else:
                r.abort()

        if not self.page.url == DEST:
            self.page.route("**/*", route)
            self.page.goto(DEST)
        path = Path(folder) / "Example.pdf"
        path.write_bytes(b"synthetic pdf payload")
        self.page.locator("#resume").set_input_files(path)
        fields = {"name": {"selector": "#name", "kind": "value"},
                  "local": {"selector": "#yes", "kind": "pressed"},
                  "consent": {"selector": "#consent", "kind": "checked"}}
        inventory = dict(source_url=DEST.removesuffix("/application"), job_id=job,
                         coverage="complete_observed_path", questions=[
                             dict(id=k, required=True, draft_answer=v)
                             for k, v in (("name", "Example Candidate"), ("local", True),
                                          ("consent", False))])
        return AshbyContinue(self.page, mode=mode, inventory=inventory, destination=DEST,
                             title="Example Engineer", root_selector="#application",
                             title_selector="h1", fields=fields,
                             attachments={"resume": "#resume"},
                             staged={"resume": {"path": path, "staged_sha256":
                                                sha256(path.read_bytes()).hexdigest()}},
                             receipt_selector="#receipt", receipt_text="Example receipt",
                             attempt_path=Path(folder) / "attempt.lock")

    def test_ashby_agent_only_current_version_can_submit(self):
        with tempfile.TemporaryDirectory() as d:
            adapter = self._ashby(d)
            with self.assertRaisesRegex(ValueError, "exact official Ashby"):
                self._ashby(d, job="wrong")
            approved = adapter.review()["sha256"]
            with self.assertRaisesRegex(ValueError, "requires approval"):
                adapter.activate()
            with self.assertRaisesRegex(ValueError, "requires approval"):
                adapter.activate("old")
            self.page.locator("#consent").check()
            with self.assertRaisesRegex(ValueError, "Field readback differs"):
                adapter.activate(approved)
            self.page.locator("#consent").uncheck()
            self.page.locator("#extra").set_input_files({
                "name": "Unreviewed.pdf", "mimeType": "application/pdf", "buffer": b"private"})
            with self.assertRaisesRegex(Exception, "Unreviewed browser attachment"):
                adapter.activate(approved)
            self.page.locator("#extra").set_input_files([])
            self.page.locator("#resume").set_input_files({
                "name": "Example.pdf", "mimeType": "application/pdf", "buffer": b"replacement"})
            with self.assertRaisesRegex(ValueError, "modified browser attachment"):
                adapter.activate(approved)
            restarted = self._ashby(d)
            self.assertEqual(self.posts, [])
            adapter.activate(approved)
            self.page.locator("#receipt").wait_for()
            self.assertIn("Example receipt", adapter.receipt()["text"])
            with self.assertRaisesRegex(ValueError, "already attempted"):
                restarted.activate(approved)
            self.assertEqual(len(self.posts), 1)

    def test_ashby_user_mode_never_activates(self):
        with tempfile.TemporaryDirectory() as d:
            adapter = self._ashby(d, mode="user_submits")
            with self.assertRaisesRegex(ValueError, "Only the user"):
                adapter.activate(adapter.review()["sha256"])
            self.assertEqual(self.posts, [])
            self.page.get_by_role("button", name="Submit Application").click()
            self.page.locator("#receipt").wait_for()
            self.assertEqual(len(self.posts), 1)
