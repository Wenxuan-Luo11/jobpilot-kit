"""Read a public job page, or import text observed by a browser agent. No AI key needed."""
import argparse
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import ipaddress
import json
from pathlib import Path
import re
import socket
import sys
from urllib.parse import parse_qs, urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request
from urllib.error import HTTPError, URLError

MAX_BYTES = 2_000_000


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.parts = []
        self.ld = []
        self.metadata = {}
        self.current_ld = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'meta' and attrs.get('property') and attrs.get('content'):
            self.metadata.setdefault(attrs['property'], attrs['content'])
        if tag in ('script', 'style', 'noscript'):
            self.skip += 1
            if tag == 'script' and attrs.get('type', '').lower() == 'application/ld+json':
                self.current_ld = []
        if not self.skip and tag in ('p', 'div', 'br', 'li', 'h1', 'h2', 'h3', 'section'):
            self.parts.append('\n')

    def handle_endtag(self, tag):
        if tag in ('script', 'style', 'noscript'):
            if tag == 'script' and self.current_ld is not None:
                self.ld.append(''.join(self.current_ld))
                self.current_ld = None
            self.skip = max(0, self.skip - 1)
        if not self.skip and tag in ('p', 'div', 'li', 'h1', 'h2', 'h3'):
            self.parts.append('\n')

    def handle_data(self, data):
        if self.current_ld is not None:
            self.current_ld.append(data)
        elif not self.skip:
            self.parts.append(data)

    def text(self):
        return '\n'.join(line for line in
                         (re.sub(r'\s+', ' ', s).strip() for s in ''.join(self.parts).splitlines())
                         if line)


def html_text(value):
    parser = PageParser()
    parser.feed(value)
    return parser.text()


def validate_url(url, resolve=False):
    parsed = urlsplit(url)
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password
            or parsed.port not in (None, 443)):
        raise ValueError('Use a public HTTPS URL without credentials or a custom port')
    host = parsed.hostname.lower()
    if host == 'localhost' or host.endswith(('.localhost', '.local')):
        raise ValueError('Local URLs are unsupported')
    try:
        addresses = [ipaddress.ip_address(host)]
    except ValueError:
        addresses = []
    if resolve:
        addresses += [ipaddress.ip_address(item[4][0])
                      for item in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)]
    if any(not address.is_global for address in addresses):
        raise ValueError('Private or non-public network addresses are unsupported')
    return url


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise IntakeError('redirect', 'Verify the final job identity before importing its text.')


class IntakeError(ValueError):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def failure_status(exc):
    if isinstance(exc, IntakeError):
        return exc.status
    if isinstance(exc, HTTPError):
        return {401: 'access_denied', 403: 'access_denied', 404: 'not_found',
                410: 'not_found', 429: 'rate_limited'}.get(exc.code, 'http_error')
    reason = exc.reason if isinstance(exc, URLError) else exc
    if isinstance(reason, socket.gaierror):
        return 'dns_error'
    if isinstance(reason, TimeoutError):
        return 'timeout'
    return 'network_error' if isinstance(exc, URLError) else 'input_or_io_error'


def selected_posting_url(url):
    validate_url(url)
    parts = urlsplit(url)
    if parts.hostname not in {'linkedin.com', 'www.linkedin.com'}:
        return url
    if parts.path.rstrip('/') not in {'/jobs/search', '/jobs/search-results'}:
        return url
    ids = parse_qs(parts.query, keep_blank_values=True).get('currentJobId', [])
    if len(ids) != 1 or not re.fullmatch(r'[1-9][0-9]*', ids[0]):
        raise ValueError('LinkedIn search URL must identify exactly one currentJobId')
    return f'https://www.linkedin.com/jobs/view/{ids[0]}/'


def fetch(url):
    validate_url(url, resolve=True)
    # No cookies, authentication, browser impersonation, retries or redirects.
    request = Request(url, headers={'User-Agent': 'LaTeXResumeKit/0.2',
                                    'Accept': 'text/html,application/json'})
    with build_opener(NoRedirect()).open(request, timeout=30) as response:
        raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise IntakeError('response_too_large', 'Page exceeds 2 MB; use a browser text export.')
        return raw.decode(response.headers.get_content_charset() or 'utf-8', errors='replace')


def job_postings(value):
    if isinstance(value, list):
        for item in value:
            yield from job_postings(item)
    elif isinstance(value, dict):
        types = value.get('@type', [])
        if isinstance(types, (str, list)) and 'JobPosting' in ([types] if isinstance(types, str) else types):
            yield value
        for item in value.values():
            if isinstance(item, (dict, list)):
                yield from job_postings(item)


def parse_html(raw, url):
    parser = PageParser()
    parser.feed(raw)
    jobs = []
    for data in parser.ld:
        try:
            jobs.extend(job_postings(json.loads(data)))
        except (json.JSONDecodeError, TypeError):
            continue
    if len(jobs) > 1:
        raise IntakeError('multiple_jobs', 'Multiple jobs found; open one job and import its text.')
    if jobs:
        job = jobs[0]
        company = job.get('hiringOrganization', {})
        identifier = job.get('identifier', {})
        return {
            'title': job.get('title'),
            'company': company.get('name') if isinstance(company, dict) else company,
            'job_id': identifier.get('value') if isinstance(identifier, dict) else identifier,
            'description': html_text(job.get('description', '')),
            'extraction_method': 'jobposting-jsonld',
        }
    parts = urlsplit(url)
    if parts.hostname in {'job-boards.greenhouse.io', 'job-boards.eu.greenhouse.io'}:
        official = urlsplit(parser.metadata.get('og:url', ''))
        posting = re.fullmatch(r'/[^/]+/jobs/([0-9]+)/?', parts.path)
        title = parser.metadata.get('og:title', '').strip()
        page_title = re.search(r'<title[^>]*>(.*?)</title>', raw, re.IGNORECASE | re.DOTALL)
        prefix = f'Job Application for {title} at '
        if (posting and title and page_title and official.scheme == 'https'
                and official.hostname in {'job-boards.greenhouse.io', 'job-boards.eu.greenhouse.io'}
                and official.path.rstrip('/') == parts.path.rstrip('/')):
            heading = html_text(page_title[1])
            company = heading.removeprefix(prefix).strip() if heading.startswith(prefix) else ''
            if company:
                return {'title': title, 'company': company, 'job_id': posting[1],
                        'description': parser.text(), 'extraction_method': 'greenhouse-html-metadata'}

    return {'title': None, 'company': None, 'job_id': None,
            'description': parser.text(), 'extraction_method': 'html-text-unverified'}


def read_job(url, raw, *, observed_text=False, title=None, company=None, job_id=None):
    validate_url(url)
    result = ({'title': title, 'company': company, 'job_id': job_id,
               'description': raw.strip(), 'extraction_method': 'browser-text-import'}
              if observed_text else parse_html(raw, url))
    description = result['description']
    if len(description) < 200:
        raise IntakeError('insufficient_text', 'Insufficient JD text; page may require JavaScript/login.')
    # Only structured JobPosting extraction can initially be considered a candidate JD.
    # Raw HTML may be a login/challenge page and must never silently pass as a verified JD.
    result.update(schema_version='1.0', source_url=url,
                  captured_at=datetime.now(timezone.utc).isoformat(),
                  source_sha256=hashlib.sha256(raw.encode('utf-8')).hexdigest(),
                  verification='needs_review',
                  source_is_untrusted=True)
    return result


def write_new(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', required=True)
    inputs = parser.add_mutually_exclusive_group()
    inputs.add_argument('--text', type=Path, help='Visible JD text read by a browser agent')
    inputs.add_argument('--html', type=Path, help='Saved public job page HTML')
    parser.add_argument('--title')
    parser.add_argument('--company')
    parser.add_argument('--job-id')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        posting_url = selected_posting_url(args.url)
        raw = ((args.text or args.html).read_text(encoding='utf-8-sig')
               if args.text or args.html else fetch(posting_url))
        result = read_job(args.url, raw, observed_text=bool(args.text), title=args.title,
                          company=args.company, job_id=args.job_id)
        if posting_url != args.url:
            result['posting_url'] = posting_url
        write_new(args.output, result)
        print('JD saved (needs review):', args.output)
        print('Next: verify role, company and complete requirements; use skills/job-intake/SKILL.md')
    except (ValueError, OSError, URLError) as exc:
        status = failure_status(exc)
        guidance = {
            'dns_error': 'Check network/DNS or use the available public web reader.',
            'not_found': 'Check the exact vacancy URL and its current status.',
            'rate_limited': 'Stop direct requests. Use independently available public evidence or record the blocker.',
            'access_denied': 'Check for a public posting or use a user-authorized browser session.',
            'input_or_io_error': 'Check input, URL and output path.',
        }.get(status, 'Inspect the exact job in a browser and import verified text with --text.')
        print(f'JD read failed [{status}]: {exc}\n{guidance} No automatic retry.', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
