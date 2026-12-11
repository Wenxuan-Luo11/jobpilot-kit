"""Validate and export observed application questions; never fills or submits a website."""
import argparse
import json
from pathlib import Path
import sys
from job_reader import validate_url, write_new


def inventory(data):
    validate_url(data['source_url'])
    if not isinstance(data.get('pages'), list) or not data['pages']:
        raise ValueError('pages must contain the observed steps')
    seen = set()
    questions = []
    unread = []
    for page in data['pages']:
        if page['id'] in seen:
            raise ValueError('Duplicate page id')
        seen.add(page['id'])
        if type(page.get('observed')) is not bool:
            raise ValueError('Each page needs an explicit observed boolean')
        if not page['observed']:
            unread.append(page['id'])
            if page.get('questions'):
                raise ValueError('Unobserved pages cannot contain asserted questions')
        for question in page.get('questions', []):
            if not isinstance(question.get('text'), str) or not question['text'].strip():
                raise ValueError('Question text must be copied from the observed page')
            if type(question.get('required')) is not bool:
                raise ValueError('required must be a boolean')
            if not isinstance(question.get('options', []), list):
                raise ValueError('options must be an array')
            answer = question.get('draft_answer')
            if answer is not None and not question.get('evidence'):
                raise ValueError('Draft answers require evidence; leave unknowns null')
            questions.append(dict(question, page_id=page['id']))
    if type(data.get('review_reached')) is not bool:
        raise ValueError('review_reached must be an explicit boolean')
    if not isinstance(data.get('blocker'), (str, type(None))):
        raise ValueError('blocker must be text or null')
    complete = not unread and data['review_reached'] and not data.get('blocker')
    return dict(schema_version='1.0', source_url=data['source_url'],
                job_id=data.get('job_id'), captured_at=data['captured_at'],
                coverage='complete_observed_path' if complete else 'partial',
                unread_pages=unread, blocker=data.get('blocker'),
                questions=questions, review_reached=data['review_reached'],
                submitted=False,
                note='Coverage is based on agent observations; conditional branches may differ.')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('observations', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = inventory(json.loads(args.observations.read_text(encoding='utf-8-sig')))
        write_new(args.output, result)
        print('Question inventory:', result['coverage'], '-', args.output)
        if result['blocker']:
            print('Blocked:', result['blocker'])
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print('Question inventory failed:', exc, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
