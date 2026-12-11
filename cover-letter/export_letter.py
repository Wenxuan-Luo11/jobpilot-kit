"""Export a one-page cover letter from UTF-8 JSON with the résumé kit compiler."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
ESCAPES = dict(zip('\\{}$&#_%~^', [
    r'\textbackslash{}', r'\{', r'\}', r'\$', r'\&', r'\#',
    r'\_', r'\%', r'\textasciitilde{}', r'\textasciicircum{}',
]))
ESCAPES.update({'‘': r'\textquoteleft{}', '’': r'\textquoteright{}',
                '“': r'\textquotedblleft{}', '”': r'\textquotedblright{}',
                '–': '--', '—': '---'})


def escape(value):
    return ''.join(ESCAPES.get(char, char) for char in ' '.join(value.split()))


def render_source(data):
    for key in ('name', 'role', 'recipient', 'greeting', 'closing'):
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise ValueError(f'{key} must be a non-empty string')
    paragraphs = data.get('paragraphs')
    if not isinstance(paragraphs, list) or not paragraphs or any(
        not isinstance(p, str) or not p.strip() for p in paragraphs
    ):
        raise ValueError('paragraphs must be a non-empty list of non-empty strings')
    contact = [escape(data['location'])] if data.get('location') else []
    phone = data.get('phone', '')
    if phone:
        dial = re.sub(r'[\s().-]', '', phone)
        if not re.fullmatch(r'\+?[0-9]+', dial):
            raise ValueError('phone must contain one dialable number')
        contact.append(r'\href{tel:' + dial + '}{' + escape(phone) + '}')
    email = data.get('email', '')
    if email:
        if not re.fullmatch(r'[A-Za-z0-9._+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}', email):
            raise ValueError('email contains unsupported characters or is invalid')
        contact.append(r'\href{mailto:\detokenize{' + email + '}}{' + escape(email) + '}')
    body = [escape(data['greeting']), *map(escape, paragraphs),
            escape(data['closing']) + r'\\' + escape(data['name'])]
    values = {'NAME': escape(data['name']), 'ROLE': escape(data['role']),
              'RECIPIENT': escape(data['recipient']),
              'CONTACT': r' \enspace/\enspace '.join(contact), 'BODY': '\n\n'.join(body)}
    return re.sub(r'@@([A-Z]+)@@', lambda m: values[m[1]],
                  (HERE / 'letter.tex').read_text(encoding='utf-8'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--compiler', type=Path,
                        default=HERE.parent / 'resume_pdf.py')
    args = parser.parse_args()
    try:
        import pymupdf
        if args.output.suffix.lower() != '.pdf':
            raise ValueError('--output must end in .pdf')
        suffixes = ('.pdf', '.tex', '.build.log')
        if any(args.output.with_suffix(ext).exists() for ext in suffixes):
            raise ValueError('An output already exists. Choose a new filename.')
        source = render_source(json.loads(args.input.read_text(encoding='utf-8-sig')))
        with tempfile.TemporaryDirectory(prefix='letter-export-') as tmp:
            root = Path(tmp)
            project = root / 'source'
            project.mkdir()
            main_tex = project / 'main.tex'
            main_tex.write_text(source, encoding='utf-8')
            pdf = root / 'letter.pdf'
            result = subprocess.run([sys.executable, str(args.compiler.resolve()), str(main_tex),
                                     '--output', str(pdf)])
            if result.returncode:
                log = pdf.with_suffix('.build.log')
                if log.exists():
                    print(log.read_text(encoding='utf-8'), file=sys.stderr)
                return 1
            with pymupdf.open(pdf) as doc:
                if len(doc) != 1:
                    print(f'Draft is {len(doc)} pages. Shorten the body and rerun. '
                          'No final PDF was written.', file=sys.stderr)
                    return 2
            args.output.parent.mkdir(parents=True, exist_ok=True)
            for ext in suffixes:
                with pdf.with_suffix(ext).open('rb') as src, args.output.with_suffix(ext).open('xb') as dst:
                    shutil.copyfileobj(src, dst)
        print(f'One-page PDF exported to {args.output}')
    except ImportError:
        print('Install PyMuPDF in the Python environment used to run this script.', file=sys.stderr)
        return 1
    except (OSError, ValueError, TypeError, subprocess.CalledProcessError) as exc:
        print(f'Export failed: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
