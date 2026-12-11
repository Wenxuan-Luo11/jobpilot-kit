"""Run the public synthetic intake, question inventory and material exports."""
import argparse
import json
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("build/quickstart"))
    args = parser.parse_args()
    out = args.output_dir.resolve()
    out.mkdir(parents=True, exist_ok=False)
    root = Path(__file__).resolve().parent

    def run(script, *arguments):
        subprocess.run([sys.executable, str(root / script), *map(str, arguments)],
                       cwd=root, check=True)

    run("job_reader.py", "--url", "https://careers.example.com/jobs/example",
        "--html", "examples/job.html", "--output", out / "jd.json")
    run("application_questions.py", "examples/application-observations.json",
        "--output", out / "questions.json")
    run("resume_pdf.py", "examples/main.tex", "--edits", "examples/edits.json",
        "--output", out / "resume.pdf")
    run("cover-letter/export_letter.py", "cover-letter/example.json",
        "--output", out / "cover-letter.pdf")
    import pymupdf
    for name in ("resume.pdf", "cover-letter.pdf"):
        with pymupdf.open(out / name) as doc:
            if len(doc) != 1:
                raise RuntimeError(f"{name} must be one page")
    jd = json.loads((out / "jd.json").read_text(encoding="utf-8"))
    questions = json.loads((out / "questions.json").read_text(encoding="utf-8"))
    if jd["verification"] != "needs_review" or questions["submitted"] is not False:
        raise RuntimeError("Unexpected synthetic intake or application status")
    print(f"Synthetic example complete at {out}. No application submitted.")


if __name__ == "__main__":
    main()
