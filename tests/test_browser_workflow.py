"""Real Chromium tests. Every network request is intercepted by the fixture."""
from hashlib import sha256
import os
from pathlib import Path
import tempfile
import unittest

from browser_workflow import BrowserContinue, capture_job
from intake_workflow import start

DEST = "https://employer.example/apply/123"
ACTION = "https://employer.example/continue"
RESP = "Build and test Python integrations for the operations team."
REQ = "Experience with API integration and reliable error handling."
JD = f"""<h1>Example Engineer</h1><p id=org>Example Company</p>
<p id=location>Amsterdam</p><article>Example Engineer. Join a small operations
team supporting local customers. {RESP} {REQ} Work with colleagues across the
company and document the work for the team.</article>"""
SELECTORS = dict(title="h1", company="#org", location="#location", description="article")


@unittest.skipUnless(os.environ.get("RUN_BROWSER_TESTS") == "1", "browser suite is opt-in")
class BrowserTest(unittest.TestCase):
    def setUp(self):
        from playwright.sync_api import sync_playwright
        self.pw = sync_playwright().start()
        self.addCleanup(self.pw.stop)
        chrome = os.environ.get("CHROME_EXECUTABLE")
        self.browser = self.pw.chromium.launch(**({"executable_path": chrome} if chrome else {}))
        self.addCleanup(self.browser.close)
        self.page = self.browser.new_context(service_workers="block").new_page()
        self.posts = []

    def fixture(self, route):
        url = route.request.url
        if url == DEST:
            route.fulfill(content_type="text/html", body="""
            <form method=post action=/continue enctype=multipart/form-data>
            <input type=hidden name=job_id value=123>
            <label>Start <input name=start value=February></label>
            <input type=file name=resume><button id=next>Continue</button>
            </form>""")
        elif url == ACTION and route.request.method == "POST":
            self.posts.append(route.request.post_data_buffer)
            route.fulfill(content_type="text/html", body="<h1 id=receipt>Received MOCK-123</h1>")
        elif url in self.job_pages:
            route.fulfill(content_type="text/html", body=JD)
        else:
            route.abort()

    job_pages = [
        "https://nl.linkedin.com/jobs/view/example-engineer-123",
        "https://nl.linkedin.com/jobs/view/example-engineer-124",
        "https://nl.indeed.com/viewjob?jk=abcdef1234567890",
        "https://nl.indeed.com/viewjob?jk=abcdef1234567891",
    ]

    def _import_board(self, source, correct, wrong):
        self.page.route("**/*", self.fixture)
        state = start(source, lambda _: "<html>Sign in</html>")
        for target in (wrong, correct):
            self.page.goto(target)
            args = dict(selectors=SELECTORS, responsibilities=RESP, requirements=REQ)
            if target == wrong:
                with self.assertRaisesRegex(ValueError, "different posting"):
                    capture_job(self.page, state, **args)
            else:
                result = capture_job(self.page, state, **args)
                self.assertEqual(result["job"]["source_url"], correct)
                self.assertEqual(result["route"], "browser")
                self.assertEqual(result["job"]["verification"], "needs_review")

    def test_linkedin_browser_import_and_wrong_id(self):
        self._import_board("https://www.linkedin.com/jobs/search/?currentJobId=123",
                           *self.job_pages[:2])

    def test_indeed_browser_import_and_wrong_id(self):
        self._import_board(self.job_pages[2] + "&from=search", *self.job_pages[2:])

    def _form(self, mode, path):
        self.page.route("**/*", self.fixture)
        self.page.goto(DEST)
        self.page.locator("[name=resume]").set_input_files(path)
        staged = {"resume": {"path": path, "staged_sha256": sha256(path.read_bytes()).hexdigest()}}
        inventory = dict(source_url="https://employer.example/jobs/123", job_id="123",
                         coverage="complete_observed_path", questions=[
                             dict(id="start", required=True, draft_answer="February")])
        return BrowserContinue(self.page, mode=mode, inventory=inventory, destination=DEST,
                               action=ACTION, form_selector="form", control_selector="#next",
                               staged=staged, receipt_selector="#receipt")

    def test_agent_continue_requires_current_approval_and_posts_once(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "Resume.pdf"
            path.write_bytes(b"synthetic file")
            adapter = self._form("approved_agent", path)
            approval = adapter.review()["sha256"]
            with self.assertRaisesRegex(ValueError, "requires approval"):
                adapter.activate()
            with self.assertRaisesRegex(ValueError, "requires approval"):
                adapter.activate("stale")
            self.page.locator("[name=start]").fill("March")
            with self.assertRaisesRegex(ValueError, "Field readback differs"):
                adapter.activate(approval)
            self.page.locator("[name=start]").fill("February")
            self.page.locator("[name=resume]").set_input_files(
                {"name": path.name, "mimeType": "application/pdf", "buffer": b"changed"})
            with self.assertRaisesRegex(ValueError, "modified browser attachment"):
                adapter.activate(approval)
            self.page.locator("[name=resume]").set_input_files(path)
            self.assertEqual(self.posts, [])
            adapter.activate(approval)
            self.page.wait_for_url(ACTION)
            self.assertEqual(adapter.receipt()["text"], "Received MOCK-123")
            with self.assertRaisesRegex(ValueError, "already attempted"):
                adapter.activate(approval)
            self.assertEqual(len(self.posts), 1)

    def test_user_handoff_never_enables_agent_continue(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "Resume.pdf"
            path.write_bytes(b"synthetic file")
            adapter = self._form("user_submits", path)
            with self.assertRaisesRegex(ValueError, "Only the user"):
                adapter.activate(adapter.review()["sha256"])
            self.assertEqual(self.posts, [])
            # Simulate the human at the browser, outside the agent adapter.
            self.page.get_by_role("button", name="Continue").click()
            self.assertEqual(adapter.receipt()["text"], "Received MOCK-123")
            self.assertEqual(len(self.posts), 1)
