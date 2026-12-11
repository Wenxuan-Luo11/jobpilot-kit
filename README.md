<div align="center">

# JobPilot Kit ✈️📄
### Human-in-the-Loop Job Application Harness: Verifiable Intake, Layout-Safe LaTeX & Approval-Gated Submission

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue.svg?logo=python&logoColor=white)](https://www.python.org/)
[![TeX Engine: Tectonic](https://img.shields.io/badge/LaTeX-Tectonic-teal.svg)](https://tectonic-typesetting.github.io/)
[![Browser Evals: Playwright](https://img.shields.io/badge/Evals-Playwright%20Chromium-green.svg)](https://playwright.dev/)
[![Version: 0.2.0](https://img.shields.io/badge/Version-0.2.0-orange.svg)](VERSION)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

*Go from a job posting to a reviewed application without losing factual accuracy, breaking LaTeX layouts, or letting an agent submit the wrong version behind your back.*

[Why This Exists](#why-this-exists) • [Architecture](#architecture) • [Hard Problems Solved](#field-problems) • [Failure-Driven Evals](#evals) • [Quickstart](#quickstart) • [Boundaries](#boundaries)

---

</div>

## 📌 Executive Summary

**JobPilot Kit** (`v0.2.0`) started with a narrow, practical problem: tailoring a single LaTeX résumé to a job description without drifting from the candidate's real facts or breaking a one-page layout.

Using it as a **builder-as-user across 30+ real applications (developer-reported)** exposed why "one-click mass-apply" tools fail candidates: the hard part isn't generating text faster—it's making every step **inspectable, recoverable when job boards break, and strictly gated before submission**.

JobPilot Kit structures the workflow into four verifiable stages (**F1–F4**) backed by deterministic Python scripts, reusable agent skills (`skills/`), and Chromium-based regression tests. It requires **no Overleaf login and no dedicated AI API key**—you bring your own LLM/agent and keep candidate files local until you authorize an upload.

---

## 🛡️ Design Ethos & Platform Compliance

JobPilot Kit is designed around a simple principle: **respect the recruiter's time and respect platform rules.**

- **No Bypass of Platform Restrictions:** The kit can read accessible public job pages. It does not circumvent login walls, `429` rate limits, CAPTCHAs, or anti-automation restrictions on LinkedIn, Indeed, or employer portals. When a site restricts automated access, that automated path stops. The user can import the job description manually.
- **Candidate-Grounded, Human-Reviewed:** The scripts do not invent qualifications or send unattended applications. Tailored résumés, cover letters, and form answers use the candidate's confirmed history and require explicit human review before submission.

---

<a name="why-this-exists"></a>

## 🎯 Why This Exists: Speed Is the Wrong Optimization Target

Many job-application tools optimize for volume and full autonomy. In practice, optimizing for speed without verification creates two immediate failure modes:

1. **Silent Factual & Form Errors:** An automated pipeline can fill dozens of forms quickly, but if it misreads a role, drifts into unverified résumé claims, misses a conditional dropdown, or misanswers a work-authorization question, applying faster only multiplies mistakes.
2. **Fragile Job-Board & ATS Failures:** LinkedIn, Indeed, and employer portals fail in completely different ways—rate limits (`429`), DNS/sandbox blocks, dynamic empty shells, login walls, or deceptive buttons. When automation breaks mid-flight without a recovery path, the maintenance burden falls right back onto the candidate.

JobPilot Kit takes the opposite stance: **keep the candidate in control of every consequential decision**, while automating the repetitive inspection, LaTeX compilation, and pre-submission verification.

---

<a name="architecture"></a>

## 🏗️ System Architecture (F1–F4)

Each stage grew directly out of a real bottleneck encountered during live applications:

```mermaid
flowchart TD
    subgraph F1["F1 · Verifiable JD Intake (job_reader.py / intake_workflow.py)"]
        A[Job URL / Posting] --> B{Public Fetch<br/>JSON-LD / HTML}
        B -->|Blocked / 429 / Empty| C[Fallback Source or<br/>Browser / Manual Import]
        B -->|Success| D[Identity-Verified JD Record<br/>URL + Job ID + Hash]
        C --> D
    end

    subgraph F2["F2 · Layout-Safe Tailoring (resume_pdf.py / cover-letter/)"]
        D --> E[Original Master .tex<br/>+ Verified Candidate Facts]
        E --> F[Exact-Match Literal Edits<br/>No Overwrites]
        F --> G[Tectonic Local Compile<br/>One-Page PDF + .tex Snapshot + Log]
    end

    subgraph F3["F3 · ATS Form Auditing (application_questions.py / application_review.py)"]
        G --> H[Field Inventory<br/>Required / Optional / Conditional]
        H --> I[Draft Answers + Read-Back<br/>Flag Unconfirmed Fields & Files]
    end

    subgraph F4["F4 · Approval-Gated Submission (browser_workflow.py / ashby_workflow.py)"]
        I --> J{Explicit Candidate<br/>Approval Gate}
        J -->|Hash Mismatch / Drift| K[Block Submission<br/>Invalidate Stale Approval]
        J -->|User Submits OR<br/>Single Approved Click| L[Submit Once +<br/>Verify Employer Receipt]
    end

    style F1 fill:#f8f9fa,stroke:#0d6efd,stroke-width:2px
    style F2 fill:#f1f8ff,stroke:#0969da,stroke-width:2px
    style F3 fill:#fff8e6,stroke:#bf8700,stroke-width:2px
    style F4 fill:#f6ffed,stroke:#52c41a,stroke-width:2px
```

| Stage | Core Problem Solved | Deliverable to the Candidate | Key Modules |
| :--- | :--- | :--- | :--- |
| **F1 · Verify JD** | Great materials mean nothing if tailored to the wrong role. | Source-tracked JD JSON with job ID, capture timestamp, and hash—plus resumable fallback import when blocked. | `job_reader.py`, `intake_workflow.py`, `skills/job-intake/` |
| **F2 · Tailor Materials** | Multi-round edits cause factual drift and broken layouts. | Freshly compiled 1-page LaTeX résumé & cover letter PDFs from the master template, with `.tex` snapshots and build logs. | `resume_pdf.py`, `cover-letter/`, `skills/resume-tailoring/`, `skills/cover-letter-writer/` |
| **F3 · Audit Form** | Labels hide required dropdowns, conditional questions, and failed uploads. | Structured inventory of observed questions, draft answers, read-back checks, and explicit `unconfirmed` flags (`submitted=false`). | `application_questions.py`, `application_review.py` |
| **F4 · Submit & Receipt** | "Filled" ≠ "submitted", and a `Continue` button can trigger immediate submission. | Candidate self-submission or a single explicitly approved submission, followed by employer receipt verification. | `browser_workflow.py`, `ashby_workflow.py` |

---

<a name="field-problems"></a>

## 🛠️ Four Hard Problems Solved in the Field

### 1. Engineering Precision ≠ Writing Craft
Coding agents excel at narrow literal edits, fact-checking, and LaTeX compilation—but after multiple rewrite loops, they tend to produce stiff prose and **Summary drift** (copying metrics from experience bullets into the top summary until it loses focus).
- **Solution:** Every application resets to the original master `.tex`, verified JD, and confirmed candidate facts. The Summary stays focused on *who you are and why this team*, while experience bullets carry the proof. For cover letters, the workflow keeps existing drafts first and recommends using a stronger general-purpose writing model for drafting/second-reads, reserving the coding agent for factual checks and layout-safe compilation.

### 2. Preserving Role Identity When Job Boards Block Access
During live use, intake failed in three distinct ways: sandbox DNS failures, LinkedIn `429` rate limits, and browser tools that could read a window title without verifying the URL. A single retry loop cannot fix these.
- **Solution:** `job_reader.py` and `intake_workflow.py` preserve the failure reason and original job ID, then fall back to independent public sources, employer career pages, or user-opened browser imports—verifying role identity on every hop (e.g., catching two near-identical employer postings that carried different official job IDs).

### 3. "Typed" ≠ "Selected" and "Picked" ≠ "Attached"
Real ATS forms silently drop inputs: searchable skill widgets require typing, waiting for results, and clicking a candidate tag; file pickers can return success without displaying the updated filename; optional salary fields or nuanced visa/sponsorship questions are easily missed or conflated.
- **Solution:** F3 requires an explicit field inventory (required, optional, conditional), post-fill DOM read-back, and a strict rule: **confirm via visible tag/filename evidence, or explicitly report the field as unconfirmed to the user.**

### 4. Stopping at the Exact Right Moment (The `Continue` Trap)
On a real employer portal, a button labeled `Continue` looked like a next-page navigation step—but immediately submitted the application.
- **Solution:** The approval gate lives inside the browser adapter that performs the click (`browser_workflow.py` / `ashby_workflow.py`). Before clicking, it re-verifies the target role, live form answers, and **attachment file contents**. If an answer changes—or if a PDF is overwritten with the same filename—the prior approval is invalidated. After a single authorized click, if the confirmation state is ambiguous, the workflow checks for a receipt instead of clicking again.

---

<a name="evals"></a>

## 📊 Failure-Driven Evals & Verification

Rather than inventing synthetic benchmarks up front, JobPilot Kit follows a **failure-driven eval loop**: reproducible failures discovered during live applications inform a deterministic pass/fail regression test.

| Eval Suite | What It Tests | Empirical / Regression Result |
| :--- | :--- | :--- |
| **F1 · JD Retrieval Benchmark** (`evals/`) | Compares CLI direct fetch vs. independent web path across **48 fixed job URLs** for field and body-anchor hits (logging `429`s, unavailable pages, and empty shells separately). | CLI hit **12/48**, independent web path hit **27/48**, combined coverage **30/48**—proving why fallback + manual import is essential. |
| **F2 · Layout & Overflow Regression** (`verify_resume_overflow.py`) | Artificially overflows a résumé to 2 pages, trims only the Skills section, and asserts return to 1 page while verifying upper text coordinates, bullets, and links remain intact. | Checks that this Skills-only fix preserves upstream layout and links. |
| **F4 · Browser Approval Gate** (`tests/` + Chromium) | Runs a mock `Continue` form in Playwright Chromium that fires a real network request. Tests missing approval, stale approval, edited answers, and swapped same-name PDFs. | Request count **must equal `0`** for all unapproved/drifted states, **`1`** after current-version approval, and **`0`** on post-restart duplicate attempts. |
| **End-to-End Clean Delivery** (`verify_demo.py` + CI) | Runs from a clean checkout with synthetic JD, partial question inventory, and 2 example PDFs—verifying zero private data is required. | **26 automated tests** + Linux GitHub Actions CI passing. |

*(Note: A live Ashby application was verified end-to-end with explicit approval, attachment content read-back, single submission, and employer receipt; the generalized `ashby_workflow.py` adapter is regression-tested against synthetic browser forms covering both submission modes.)*

---

<a name="quickstart"></a>

## 🚀 Quickstart (Zero Private Data Required)

You can run the complete synthetic workflow locally without sharing any personal résumé or credentials.

### Prerequisites
- **Python 3.11+**
- **[Tectonic](https://tectonic-typesetting.github.io/)** installed and available on `PATH` *(first run downloads TeX resources automatically)*.

### 1. Run the End-to-End Synthetic Demo
```bash
git clone https://github.com/Wenxuan-Luo11/jobpilot-kit.git
cd jobpilot-kit

python -m venv .venv
# macOS/Linux:
source .venv/bin/activate

python -m pip install -r requirements-demo.txt
python verify_demo.py
```
On Windows PowerShell, run the clone and venv commands above, then use `.\.venv\Scripts\python.exe -m pip install -r requirements-demo.txt` and `.\.venv\Scripts\python.exe verify_demo.py` instead of activating the environment.

Inspect `build/quickstart/` for the generated synthetic JD, partial question inventory, one-page résumé PDF, and one-page cover letter PDF.

### 2. Run Browser Approval-Gate & Full Unit Tests
```bash
python -m pip install -r requirements-browser.txt
python -m playwright install --only-shell chromium
# On Linux, append --with-deps

# Windows PowerShell: $env:RUN_BROWSER_TESTS = '1'
# macOS/Linux: export RUN_BROWSER_TESTS=1
python -m unittest discover -s tests
```

### 3. Core CLI Commands (For Your Own Applications)
```bash
# F1: Read a public job posting (omit --html for live URLs, or pass --text for manual import)
python job_reader.py --url https://careers.example.com/jobs/example --html examples/job.html --output private/jd.json

# F2: Apply exact-match literal edits to a copy of your master .tex and compile locally
python resume_pdf.py examples/main.tex --edits examples/edits.json --output build/demo.pdf

# F3: Validate observed ATS application questions and draft answers
python application_questions.py examples/application-observations.json --output private/questions.json
```

---

<a name="boundaries"></a>

## 🔒 Support Boundaries & Privacy

- **Model-Agnostic:** No dedicated LLM API is required; these scripts do not call external models. Use with Codex or any browser-enabled LLM agent via the included [`skills/`](skills/) and [`prompts/tailor-resume.md`](prompts/tailor-resume.md).
- **Platform Reality:** Direct HTTP fetching is best-effort and does not bypass login walls, `429` rate limits, or bot challenges; LinkedIn and Indeed may require manual/browser import ([`docs/intake-recovery.md`](docs/intake-recovery.md)).
- **ATS Coverage:** Form filling and submission depend on the live page structure. Both the native HTML POST adapter and [`ashby_workflow.py`](ashby_workflow.py) require explicit candidate approval—**unattended submission is never supported**.
- **Local-First Privacy:** Candidate profiles, real JDs, logs, and compiled PDFs stay in git-ignored `private/` and `build/` directories. Source `.tex` files are never overwritten.

---

## 📚 Documentation & License

- **[Tailoring SOP](docs/tailoring-sop.md)** & **[Prompt](prompts/tailor-resume.md)**
- **[Resumable Intake Workflow](docs/intake-recovery.md)** & **[Intake Verification](docs/intake-verification.md)**
- **[Application Review & Approval Modes](docs/application-review.txt)**
- **[Cover Letter Template & CLI](cover-letter/README.txt)**
- **[F1 Benchmark Details](evals/README.txt)** & **[Release Audit](docs/release-audit.md)**

Distributed under the **MIT License** ([`LICENSE`](LICENSE)). User-provided LaTeX templates retain their own licenses and are excluded from this repository.