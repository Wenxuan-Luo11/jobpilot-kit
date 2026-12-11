F1 job intake benchmark

From the kit root:
  python evals/run_job_intake.py --mode direct --output private/f1-direct.json
  python evals/run_job_intake.py --mode public --evidence private/evidence --output private/f1-public.json

Public mode scores records saved as <case-id>.json by job_reader.py --text.
Use the input URL as source_url and verify redirects against the exact posting.
Record only titles, companies and JD body text actually observed, never expected
values inferred from the benchmark. Missing capture files are not_observed.

The fixed pilot has 12 live URLs spanning eight entry surfaces. Each case checks
title, employer and three description anchors. Passing this smoke check does
not establish full JD extraction, current opening status, or apply-link accuracy.
The 48-case dual-path comparison was executed. See docs/release-audit.md for aggregate results and the remaining reference limitation. A 401/429 is retained in
results as an observed access outcome; never retry the same blocked page blindly.
