"""Offline recovery and wrong-posting checks for the two supported boards."""
import unittest
from urllib.error import HTTPError

from intake_workflow import identity, resume, start


class IntakeWorkflowTest(unittest.TestCase):
    def cases(self):
        return [
            ("https://www.linkedin.com/jobs/view/123/?trackingId=demo",
             "https://nl.linkedin.com/jobs/view/example-engineer-123", 429),
            ("https://www.linkedin.com/jobs/search/?currentJobId=123",
             "https://www.linkedin.com/jobs/view/123/", 401),
            ("https://nl.indeed.com/viewjob?jk=abcdef1234567890&from=search",
             "https://www.indeed.com/viewjob?jk=abcdef1234567890", 403),
            ("https://nl.indeed.com/jobs?q=python&jk=abcdef1234567890",
             "https://nl.indeed.com/viewjob?jk=abcdef1234567890", 404),
        ]

    def evidence(self, url):
        responsibilities = "Build and test Python integrations for the operations team."
        requirements = "Experience with API integration and reliable error handling."
        return dict(url=url, title="Example Engineer", company="Example Company",
                    location="Amsterdam", responsibilities=responsibilities,
                    requirements=requirements, description=(
                        "Example Engineer. Join a small operations team supporting local customers. "
                        + responsibilities + " " + requirements +
                        " Work with colleagues across the company and document the work for the team."
                    ))

    def test_public_and_manual_paths_preserve_identity_after_each_failure(self):
        for url, public, status in self.cases():
            def blocked(target):
                raise HTTPError(target, status, "fixture", {}, None)
            with self.subTest(url=url):
                draft = start(url, blocked)
                self.assertEqual(draft["status"], "needs_evidence")
                self.assertIn(draft["direct"], {"rate_limited", "not_found", "access_denied"})
                for route in ("public", "browser", "paste"):
                    result = resume(draft, self.evidence(public), origin=route)
                    self.assertEqual(result["job"]["job_id"], identity(url)[1])
                    self.assertEqual(result["job"]["verification"], "needs_review")

    def test_refuses_wrong_id_unmapped_employer_and_missing_requirement(self):
        for url, public, _ in self.cases():
            with self.subTest(url=url):
                draft = start(url, lambda _: "<html>Sign in</html>")
                wrong = public.replace("123", "124")
                with self.assertRaisesRegex(ValueError, "different posting"):
                    resume(draft, self.evidence(wrong), origin="public")
                employer = "https://example.com/vacancies/456"
                with self.assertRaises(ValueError):
                    resume(draft, self.evidence(employer), origin="employer")
                mapped = self.evidence(employer) | {
                    "observed_apply_link": {"from_url": public, "destination": employer}}
                self.assertEqual(resume(draft, mapped, origin="employer")["route"], "employer")
                with self.assertRaisesRegex(ValueError, "requirements"):
                    resume(draft, self.evidence(public) | {"requirements": ""}, origin="paste")
                with self.assertRaisesRegex(ValueError, "verbatim"):
                    resume(draft, self.evidence(public) | {"requirements": "Invented eligibility"}, origin="paste")
