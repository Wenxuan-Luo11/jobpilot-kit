"""Resume an intake after public access fails, without switching postings."""
import argparse
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, urlsplit

from job_reader import failure_status, fetch, read_job, selected_posting_url, validate_url, write_new


def identity(url):
    validate_url(url)
    p = urlsplit(url)
    host = p.hostname
    if host == "linkedin.com" or host.endswith(".linkedin.com"):
        direct = re.fullmatch(r"/jobs/view/(?:[^/]+-)?([1-9][0-9]*)/?", p.path)
        if direct:
            return "linkedin", direct[1]
        ids = parse_qs(p.query, keep_blank_values=True).get("currentJobId", [])
        if p.path.rstrip("/") in {"/jobs/search", "/jobs/search-results"} and len(ids) == 1 and re.fullmatch(r"[1-9][0-9]*", ids[0]):
            return "linkedin", ids[0]
    elif host == "indeed.com" or host.endswith(".indeed.com"):
        ids = parse_qs(p.query, keep_blank_values=True).get("jk", [])
        if len(ids) == 1 and re.fullmatch(r"[a-zA-Z0-9]{8,32}", ids[0]):
            return "indeed", ids[0].lower()
    raise ValueError("Open one LinkedIn or Indeed posting and copy its link.")


def start(url, loader=fetch):
    board, key = identity(url)
    state = {"original_url": url, "board": board, "posting_id": key}
    try:
        job = read_job(url, loader(selected_posting_url(url)))
    except (OSError, ValueError) as exc:
        state["direct"] = failure_status(exc)
    else:
        state["direct"] = "candidate_needs_review"
        state["candidate"] = job
    return state | {"status": "needs_evidence", "next": [
        "Find an independent public posting or a linked employer original.",
        "If unavailable, capture the open browser page or paste the full JD with its posting URL.",
    ]}


def resume(state, evidence, *, origin):
    board, key = identity(state["original_url"])
    if (board, key) != (state["board"], state["posting_id"]):
        raise ValueError("The saved intake identity was changed.")
    if origin not in {"public", "employer", "browser", "paste"}:
        raise ValueError("Unknown evidence route.")
    source = evidence["url"]
    validate_url(source)
    if origin == "employer":
        # Capture the destination from the exact board posting, not a title search.
        link = evidence.get("observed_apply_link", {})
        if link.get("destination") != source or identity(link.get("from_url", "")) != (board, key):
            raise ValueError("Employer original needs an observed link from the exact posting.")
    elif identity(source) != (board, key):
        raise ValueError("Evidence points to a different posting.")
    for field in ("title", "company", "location", "responsibilities", "requirements"):
        if not isinstance(evidence.get(field), str) or not evidence[field].strip():
            raise ValueError(f"Missing observed {field}; do not score an incomplete JD.")
    for field in ("title", "company"):
        known = state.get("candidate", {}).get(field)
        if known and " ".join(known.casefold().split()) != " ".join(evidence[field].casefold().split()):
            raise ValueError(f"Conflicting {field}; verify the posting before scoring.")
    job = read_job(source, evidence["description"], observed_text=True,
                   title=evidence["title"], company=evidence["company"], job_id=key)
    body = " ".join(job["description"].casefold().split())
    for field in ("responsibilities", "requirements"):
        if " ".join(evidence[field].casefold().split()) not in body:
            raise ValueError(f"Observed {field} must be a verbatim excerpt from the JD.")
    return state | {"status": "observed_jd_needs_human_review", "route": origin,
                    "job": job | {"location": evidence["location"]},
                    "observed_sections": {k: evidence[k] for k in ("responsibilities", "requirements")}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--url")
    source.add_argument("--resume", type=Path)
    parser.add_argument("--evidence", type=Path)
    parser.add_argument("--route", choices=["public", "employer", "browser", "paste"])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.resume and not (args.evidence and args.route):
        parser.error("--resume requires --evidence and --route")
    try:
        result = start(args.url) if args.url else resume(
            json.loads(args.resume.read_text(encoding="utf-8-sig")),
            json.loads(args.evidence.read_text(encoding="utf-8-sig")), origin=args.route)
        write_new(args.output, result)
    except (KeyError, OSError, ValueError) as exc:
        parser.exit(2, f"Intake blocked: {exc}\n")
    print(result["status"])


if __name__ == "__main__":
    main()
