# LinkedIn and Indeed recovery

Start a local intake, then continue with the same posting identity:

```sh
python intake_workflow.py --url 'https://www.linkedin.com/jobs/view/123/' --output private/intake.json
python intake_workflow.py --resume private/intake.json --route paste --evidence private/evidence.json --output private/intake-recovered.json
```

The first command makes one direct attempt and records its outcome. An
extraction candidate remains unreviewed. A host agent then searches an
independent public source, follows the employer link observed on the exact
posting, or reads the full visible posting in a browser. If none are available,
ask for the full text pasted from the exact post. No credentials or attempts
to bypass restrictions are needed. The Python CLI validates evidence; it
does not operate a search engine or browser on its own.

For the second command, a host or user provides a UTF-8 JSON object with
`url` (where the text was observed), `title`, `company`, `location`,
`description` (full visible text), and verbatim excerpts for
`responsibilities` and `requirements`. Use routes `public`, `browser`,
`paste`, or `employer`. For `employer`, also provide
`observed_apply_link: {"from_url": "...", "destination": "..."}` with the
exact link the board actually presented. Do not invent a link based on title.
An agent must still verify source provenance, details such as language,
enrolment, work authorisation and seniority, and the completeness of the JD
before scoring. A matching excerpt is not proof that everything was captured.

Offline CI covers two LinkedIn and two Indeed cases, including tracking
parameters, a selected search URL, rate/access failures and a not-found
fixture. In each board's two cases, public evidence, browser import, and paste
each recover 2/2 supplied-evidence cases. Wrong-ID evidence is rejected 2/2
per board. These are logic checks with supplied synthetic evidence, not live
coverage estimates. The December 11 live evidence measured 0/6 direct
complete and 6/6 independent public for LinkedIn, and 0/8 direct complete and
6/8 independent public for Indeed. Human-assisted recovery was not measured
on those historical cases. See release-audit.md for experiment limits.

## Import a browser tab

Install the optional browser dependency with
`python -m pip install -r requirements-browser.txt`. A host agent can call
`browser_workflow.capture_job(page, state, ...)` on an existing Playwright
page. With a dedicated Chromium session exposing a local CDP port, use:

```sh
python browser_workflow.py --local-port 9222 --resume private/intake.json --capture private/capture.json --output private/browser-result.json
```

The capture JSON supplies `tab_url`, CSS `selectors` for exactly one visible
`title`, `company`, `location`, and `description`, plus the exact visible
`responsibilities` and `requirements` excerpts. A host should obtain these
from the actual page; selectors can vary by board and locale. The importer
reads the tab URL and fields in one browser operation, rejects a different
posting, and keeps the existing tab open. If the DOM changes or a selector
is ambiguous, fall back to paste rather than guess.
