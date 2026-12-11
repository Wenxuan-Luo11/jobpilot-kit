"""Compare direct JD reads with saved public-page records."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import time
import unicodedata

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from job_reader import failure_status, fetch, read_job, write_new


def normalized(text):
    return ' '.join(unicodedata.normalize('NFKC', text or '').casefold().split())


def grade(case, record):
    if record.get('source_url') != case['url']:
        return {'status': 'source_mismatch'}
    checks = {'title': normalized(case['title']) in normalized(record.get('title')),
              'company': normalized(case['company']) in normalized(record.get('company'))}
    description = normalized(record.get('description'))
    missing = [anchor for anchor in case['anchors'] if normalized(anchor) not in description]
    return {'status': 'pass' if all(checks.values()) and not missing else 'partial',
            'identity': checks, 'missing_anchors': missing,
            'method': record.get('extraction_method')}


def run_case(case, mode, evidence):
    start = time.monotonic()
    try:
        if mode == 'direct':
            record = read_job(case['url'], fetch(case['url']))
        else:
            path = evidence / (case['id'] + '.json')
            if not path.exists():
                return {'id': case['id'], 'mode': mode, 'status': 'not_observed'}
            record = json.loads(path.read_text(encoding='utf-8-sig'))
        result = grade(case, record)
    except (ValueError, OSError) as exc:
        result = {'status': failure_status(exc), 'detail': str(exc)}
    return {'id': case['id'], 'mode': mode,
            'seconds': round(time.monotonic() - start, 2), **result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cases', type=Path, default=Path(__file__).with_name('job-intake.json'))
    parser.add_argument('--mode', choices=('direct', 'public'), required=True)
    parser.add_argument('--evidence', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.mode == 'public' and args.evidence is None:
        parser.error('--evidence is required in public mode')
    if args.output.exists():
        parser.error('--output already exists')
    cases = json.loads(args.cases.read_text(encoding='utf-8-sig'))
    if any(not c.get('anchors') or not c['id'].replace('-', '').isalnum() for c in cases):
        parser.error('Each case requires a safe ID and at least one description anchor')
    with ThreadPoolExecutor(max_workers=4 if args.mode == 'direct' else 1) as pool:
        rows = list(pool.map(lambda c: run_case(c, args.mode, args.evidence), cases))
    write_new(args.output, rows)
    for row in rows:
        print(f"{row['id']}: {row['status']}")


if __name__ == '__main__':
    main()
