# Verification / v0.2 / 2026-12-02

- Windows, Python 3.11, Tectonic, writable workspace cache.
- 11 unit tests passed, including original PDF validation and new intake/coverage checks.
- Public CLI examples actually saved a structured JD, reported partial question coverage, and compiled the edited example PDF. The one-page demo was rendered and visually inspected.
- The new job-intake skill passed the bundled skill-creator quick validator.
- Private tailored resume compiled to one A4 page and was rendered and inspected. Existing section structure, 10pt body size and selected margins were preserved; no overlap or clipping observed. Personal source/PDF/logs are excluded from release.
- A Fontconfig configuration notice is emitted on this host; rendering succeeded. No overfull/undefined font warning appeared in the final build output.
- See intake-verification.md for the real Workday browser path, the direct-request HTTP 429 and authentication blocker. Authenticated questions and submission are unverified.
- Public package inventory excludes .git, private/, build/, caches and logs. Its final SHA256 and file inventory are recorded alongside the release ZIP, not inside it.
- Remote GitHub publication and hosted CI have not run. Linux/macOS runtime compatibility and Overleaf reference equivalence are not asserted as verified.

## 2026-12-10 verification

The public Example Applied AI Engineer fixture was built from a clean directory
as a one-page resume and a one-page cover letter. Both PDFs were rendered for
inspection. The resume portfolio link and cover-letter email link were recovered
from the actual PDFs.

Run `python verify_resume_overflow.py` from the kit with Tectonic and PyMuPDF.
The synthetic source adds enough optional Skills entries to force a second page.
The regression deletes only those entries. It checks the source file, exact
edited TeX, page count, pre-Skills text and coordinates, bullets, and the link.
The oversize fixture deliberately isolates the Skills policy.

F3/F4 local verification starts with `application_review.review_snapshot`.
It compares the proposed answers with final field readback and checks staged
file names and hashes. The returned fingerprint changes with material edits.
It depends on the caller to verify the employer destination, obtain actual
browser observations, identify required attachment fields, and retain human
approval of the snapshot. There is no browser or submission executor wired
to this function yet.

The mock HTTP integration test starts a temporary loopback server and exercises
draft field readback, same-name replacement, review fingerprint validation,
and receipt recovery after the server saves a submission and drops the socket.
The server verifies one submit request. Run with loopback network access using
`python -m unittest discover -s tests`. The current suite passes 18 tests.
This exercises the integration contract in a mock transport. Browser form
submission and live ATS receipt recovery still require a separately authorized
application with the intended materials.
