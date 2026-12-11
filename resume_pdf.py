"""Apply explicit edits to a LaTeX project copy and export a PDF using Tectonic."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def build(source, output, edits=None, engine="tectonic"):
    source, output = Path(source).resolve(), Path(output).resolve()
    if not source.is_file() or source.suffix.lower() != ".tex":
        raise ValueError("Source must be an existing .tex file")
    if output.suffix.lower() != ".pdf":
        raise ValueError("Output must end in .pdf")
    if any(output.with_suffix(suffix).exists() for suffix in (".pdf", ".tex", ".build.log")):
        raise ValueError("Output or companion file exists; choose a new filename")
    if output.is_relative_to(source.parent):
        raise ValueError("Output must be outside source project directory")
    executable = shutil.which(engine)
    if not executable:
        raise ValueError("Install Tectonic and add it to PATH, or supply --engine")
    text = source.read_text(encoding="utf-8-sig")
    for edit in edits or []:
        old, new = edit["old"], edit["new"]
        if not isinstance(old, str) or not old or not isinstance(new, str):
            raise ValueError("Edits require a nonempty old string and a new string")
        if text.count(old) != 1:
            raise ValueError("Edit must match exactly once: " + old[:60])
        text = text.replace(old, new, 1)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="resume-build-") as temp:
        project = Path(temp)/"project"
        shutil.copytree(source.parent, project, symlinks=True,
                        ignore=shutil.ignore_patterns(".git", ".aipm", ".env*", "build", "__pycache__", "*.log", "*.aux"))
        if any(p.is_symlink() for p in project.rglob("*")):
            raise ValueError("Project symlinks are unsupported; use a plain directory")
        target = project/source.name
        target.write_text(text, encoding="utf-8")
        compiled = Path(temp)/"compiled"
        compiled.mkdir()
        env = os.environ.copy()
        env.setdefault("TECTONIC_CACHE_DIR", str(Path.home()/".cache"/"latex-resume-kit"))
        try:
            result = subprocess.run([executable, "--untrusted", "--keep-logs", "--outdir", str(compiled), str(target)],
                                    cwd=project, env=env, capture_output=True, text=True,
                                    encoding="utf-8", errors="replace", timeout=600)
        except subprocess.TimeoutExpired as exc:
            raise ValueError("Compilation timed out after 600 seconds") from exc
        output.with_suffix(".build.log").write_text(result.stdout+result.stderr, encoding="utf-8")
        pdf = compiled/(source.stem+".pdf")
        if result.returncode or not pdf.is_file() or not pdf.read_bytes().startswith(b"%PDF-"):
            raise ValueError("Compilation failed; inspect " + str(output.with_suffix(".build.log")))
        shutil.copyfile(pdf, output)
        output.with_suffix(".tex").write_text(text, encoding="utf-8")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--edits", type=Path, help="JSON array of exact old/new LaTeX strings")
    parser.add_argument("--engine", default="tectonic")
    args = parser.parse_args()
    try:
        edits = json.loads(args.edits.read_text(encoding="utf-8-sig")) if args.edits else []
        if not isinstance(edits, list):
            raise ValueError("Edits JSON must be an array")
        print("PDF ready:", build(args.source, args.output, edits, args.engine))
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print("Error:", exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
