# Intake slice: v0.2

## User-visible acceptance

- Given a single job URL, save source-linked text using public HTML/JSON-LD or a browser-agent import. Report inaccessible/empty pages rather than claiming success.
- Preserve existing F2 PDF compilation and original candidate facts.
- Inspect an external application path and distinguish exact observed questions from unknown steps. Authentication gates are a supported partial result, not a completed F3 workflow.
- Keep candidate records, real JD captures and actual application observations out of the public distribution.

## Architecture and limits

The host LLM already provides reading and reasoning. The new skill connects its browser capabilities to deterministic Python storage and validation. There is no model SDK, paid API, new SaaS, credential storage, unattended login, or automatic submission. Generic URL fetching supports plain HTML and JobPosting JSON-LD; JavaScript pages use the host browser. Browser control is supplied by the host agent and is not bundled as a standalone Playwright runtime.

F3's CLI consumes agent-produced observations. It validates question evidence and coverage, not the truth of a website snapshot. Application answers are drafted by the agent, not a rules-based autofill engine. Actual authenticated Workday questions remain unverified. Any future upload/fill needs specific candidate-data authorization; final submission needs review of the particular materials and answers.

## Live experiment (2026-12-02)

A real Workday job detail was readable in the host browser. The independent Python request to the public job-data endpoint returned HTTP 429; no retry or challenge bypass was performed. The browser path Apply -> Apply Manually -> Sign in with email reached an email/password gate. The page showed seven steps: Create Account/Sign In, My Information, My Experience, Application Questions 1 of 2, Application Questions 2 of 2, Voluntary Disclosures, Review. Recruiting question wording was inaccessible before login. No candidate data was entered, no resume was uploaded, and no application was submitted.

Live source captures are private and intentionally excluded here. This establishes browser-assisted F1 and a concrete F3 blocker, not authenticated F3 completion or universal URL support. A Workday-specific public API adapter was not added after its rate limit response.

## Reproduce locally

From repository root, use fresh output names:

```sh
python -m unittest discover -s tests
python job_reader.py --url https://careers.example.com/jobs/example --html examples/job.html --output private/example-jd.json
python application_questions.py examples/application-observations.json --output private/example-questions.json
python resume_pdf.py examples/main.tex --edits examples/edits.json --output build/demo.pdf
```

Tests cover JSON-LD extraction, dynamic-shell rejection, untrusted text import, overwrite protection, local/credential URL rejection, incomplete coverage and answer evidence. CI also executes these public example commands. Cloud CI has not yet run; Linux execution remains unverified locally.
