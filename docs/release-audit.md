# Local release audit

## F1
The 48 fixed URLs were tested on both paths. Direct CLI: 12 pass, 9 partial,
27 unscored. Independent web: 27 pass, 12 unavailable, 9 empty or JS shell.
30 passed at least one path (9 passed both). A pass measures field and
description-anchor checks rather than complete extraction. Seven not-found
responses alone do not prove expiry. Greenhouse identity extraction passed
7/7 targeted retests.

The exact Workday requisition UMG-28195 now confirms the title, location and
the reference anchors. The page refers to the FUGA team and is hosted on the
Universal Music Group portal. Keep the employer identity flagged until the
reference clearly distinguishes the team from the posting organisation.
Do not update the baseline scores retroactively.

A separate six-post LinkedIn batch recovered three posts through public job
pages, one from the guest entry, and two from indexed regional job URLs.
Some direct requests still produced HTTP 429. This is a practical fallback
improvement, not an increase to the measured 48-case coverage.

## F2
The synthetic JD and both PDF exports ran from an isolated Git checkout.
The overflow check reduced two pages to one with a Skills-only edit. It
verified the source was unchanged, compared content and coordinates above
Skills, and checked bullets and the portfolio link. CI now runs the cover
letter and overflow checks as well as the earlier examples and unit tests.

## F3 and F4
The 18 local tests passed, including the mock review and receipt contract.
Two live ATS workflows were observed: readback and attachment selection in
an e-commerce employer's form, and form completion with an independently visible
receipt at another employer. The latter exposed a serious UX ambiguity: Continue actually sent
the application before specific submission approval. That fails the F4
approval acceptance criterion. The skill and workflow now require approval
before any ambiguous navigation control. This is an instruction-level fix;
the local review contract is not yet a technical gate on live browser input.
Do not count either result as full verification across live ATS platforms.

## Packaging and CI
A local candidate snapshot was cloned into a clean directory, with no remote
publication. The local CI-equivalent commands passed under Windows, using
Tectonic 0.17 and a local PyMuPDF 2.2 installation. GitHub Actions and its
Linux dependency setup were not run. The audit archive excluded private
inputs, output PDFs, logs, browser records and local profiles. Only synthetic
documents were used in the test. The next release still needs a verified
live approval gate and receipt, then CI on the intended release revision.

## Browser adapter follow-up
A real Chromium smoke suite passed with all network requests intercepted:
LinkedIn import 1/1 and wrong posting rejected 1/1; Indeed import 1/1 and
wrong posting rejected 1/1. This supplements the four offline intake cases.
The two submission modes were exercised against a browser form with an actual
Continue button and an intercepted POST. Missing or stale approval, changed
fields, and same-name file replacement sent zero POSTs. An approved agent
activation sent exactly one POST and read a receipt. In user mode the adapter
refused activation; a separate simulated human click produced the receipt.
The full local suite passed 24 tests, including four real-Chromium tests.

A separate read-only live check used a fresh Chromium session: LinkedIn
4500696693 returned 429, and Indeed jk=978291db778dfa44 returned 403.
Each was one case; neither yielded visible JD content in that browser.
An independent public index remained the separate recovery path. No
real application was opened to test the adapter. Cloud CI has not run.

## Live F4 follow-up and reusable adapter
One approved Ashby application completed with a visible first-party
success receipt. The role-specific local browser integration reused
ContinueGate, verified the exact destination, all reviewed answers and
both live browser file hashes, blocked a missing approval, and performed
one activation after explicit user approval. The page stayed at the
application URL and displayed a Success heading. Receipt detection must
inspect the content as well as the URL. No retry was sent.

This passes the agreed live scenario for that posting. The site used a JavaScript-controlled button outside a native form. The posting-specific integration is excluded from the public package. The configurable Ashby adapter now covers that interaction pattern and is exercised against synthetic browser fixtures. No second live attempt was run. No GitHub publication or cloud CI run occurred.
