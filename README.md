# LaTeX Resume Kit
For one-page cover letter export, see [the cover letter template and CLI](cover-letter/README.txt).
Apply reviewed text edits to a copy of an existing LaTeX project and export a PDF. No Overleaf login or AI API required.


## Try the complete synthetic workflow

Install Python 3.11+ and put Tectonic on PATH. Use a fresh virtual environment
(Windows: activate with `.venv\Scripts\Activate.ps1`; macOS/Linux:
`source .venv/bin/activate`). From the repository root:

```sh
python -m venv .venv
# Activate it as described above before running the next commands.
python -m pip install -r requirements-demo.txt
python verify_demo.py
```

Open `build/quickstart/` for the synthetic JD, partial question inventory,
one-page resume and one-page cover letter. An empty Tectonic cache may take a few minutes on first use while it downloads resources. The example uses fixture data;
it does not open a real application. Pick a fresh output directory with
`--output-dir build/another-run` to repeat it.

To exercise assisted and user-submitted mock applications, install Chromium
through Playwright. On Linux, add `--with-deps` to the browser install command.

```sh
python -m pip install -r requirements-browser.txt
python -m playwright install --only-shell chromium
```

Set `RUN_BROWSER_TESTS=1` (PowerShell: `$env:RUN_BROWSER_TESTS = '1'`;
macOS/Linux: `export RUN_BROWSER_TESTS=1`), then run
`python -m unittest discover -s tests`. The browser fixtures intercept
network requests and exercise the approval gate and receipt without applying
for a job. CI runs the same demo and tests, plus the resume overflow regression.

## Job intake and application questions

F1 now includes a runnable public-page reader plus a browser-agent fallback. F3 includes a reusable inspection workflow and a validated question inventory; it does not autonomously traverse application sites. Read [job-intake skill](skills/job-intake/SKILL.md) with your browser-enabled LLM agent. You can ask: "Use this skill to read this job URL, tailor my latest resume, and inspect application questions."

```sh
python job_reader.py --url https://careers.example.com/jobs/example --html examples/job.html --output private/jd.json
python application_questions.py examples/application-observations.json --output private/questions.json
```

For a live public page, omit `--html`. If fetching fails, the page needs JavaScript, or the result is incomplete, have the agent read it in its browser, save the visible JD to `private/jd-visible.txt`, then use `--text private/jd-visible.txt`. Optional metadata: `--title`, `--company`, `--job-id`. The reader extracts JobPosting JSON-LD when present; generic HTML text always requires review. It rejects short shells, local URLs, redirects and oversized responses; HTTP errors are reported without retries. It does not bypass login, 429s, bot challenges, or LinkedIn restrictions. Direct requests are best-effort, not a universal scraper or a hardened server-side URL proxy.

All outputs are created without overwriting existing files. JD records retain URL, UTC capture time, source hash, extraction method and `needs_review` status. The host LLM verifies completeness and reasons about fit; these scripts do not call a model. F3 records exact observed questions/options and evidence for draft answers, reports unseen pages and blockers, and always sets `submitted=false`. A full-path flag is an agent observation, not proof that all conditional branches were explored. Examples use fictional data. Keep actual JD captures, application answers and personal files in ignored `private/`.

See [current verification and boundaries](docs/intake-verification.md). See [release audit](docs/release-audit.md) for what passed locally and what still blocks the formal release.

The [F1 benchmark](evals/README.txt) documents the 12-job pilot and the later 48-job field-and-anchor comparison. Live availability can change, so keep reports separate from the fixed inputs.

## Setup and run
Requires Python 3.11+ and [Tectonic](https://tectonic-typesetting.github.io/), installed from its official instructions and available in PATH. First run downloads TeX resources over the network. Tested locally on Windows; other platforms are not yet locally tested.

```sh
python resume_pdf.py examples/main.tex --edits examples/edits.json --output build/demo.pdf
```
Open build/demo.pdf. The Summary should mention API integrations. A .tex snapshot and .build.log accompany the PDF. Existing output or companion files cause an error; choose a fresh name.

For Overleaf: export source ZIP, extract into a dedicated project directory, and pass the main .tex path. Keep output outside the project. Compile without --edits first. Project files (including cls/sty/images) are copied to a temporary directory, so do not put unrelated files there. This uses Tectonic's XeTeX-based engine: arbitrary pdfLaTeX/LuaLaTeX compatibility is not promised. Fonts and versions can change line breaks. Review PDFs before sending.

Edits JSON is an array of old/new strings containing literal LaTeX. Every old string must occur exactly once. Escape JSON backslashes and LaTeX special characters. No qualifications are generated automatically.

## Failures and recovery
- Engine missing: install Tectonic or pass --engine /absolute/path/to/tectonic.
- Cache permission errors: set TECTONIC_CACHE_DIR to a writable directory. PowerShell: `$env:TECTONIC_CACHE_DIR = "C:/path/to/cache"`.
- Compilation error: inspect the .build.log; check missing fonts, packages, files and malformed environments. Failed compilation does not publish a PDF.
- Ambiguous replacement: use a longer unique old fragment. Source is never overwritten.
- Timeout: compilation stops after 600 seconds. Retry with a new output name after resolving network/resource problems.

## Privacy and security
Use trusted projects only. --untrusted disables known unsafe features but is not an OS sandbox; isolate unknown projects in a VM/container. Compiler reads local project files. This tool does not upload resumes to an online compiler. Review source for external-resource commands. Logs and snapshots contain personal data; do not commit them. private/ and build/ are ignored.

## Checks
```sh
python -m unittest discover -s tests
python resume_pdf.py examples/main.tex --edits examples/edits.json --output build/demo.pdf
```
GitHub Actions runs tests and example compilation; remote CI has not yet been executed for this newly packaged project.

## Codex skills
The project includes skills for job intake, resume tailoring and cover-letter writing. Read each skill in the repository before using it.

## License
MIT for this code and the generic example. User-provided templates retain their own licenses and are excluded from this package.

## Agent-assisted tailoring
Read [SOP](docs/tailoring-sop.md) and [prompt](prompts/tailor-resume.md). Give your agent the latest TEX and JD. It asks about consequential unknowns and saves answers privately using [blank profile](examples/candidate-profile.template.json), then returns complete TEX/PDF and a short fit score. The compiler alone does not generate drafts, scores or interviews. Keep private profiles outside the public repo or in its ignored private/ directory. Resume libraries are not required.

For LinkedIn and Indeed, use the [resumable intake workflow](docs/intake-recovery.md)
if a link fails or produces unverified content. For applications, see
[user submission and approved agent submission](docs/application-review.txt).

The browser layer includes an [Ashby adapter](ashby_workflow.py) for the
observed JavaScript form pattern, plus a native HTML POST adapter.
Both use explicit candidate approval; no unattended submission is supported.
