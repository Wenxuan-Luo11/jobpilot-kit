"""Run the actual two-page to one-page regression with Tectonic and PyMuPDF."""
from pathlib import Path
import tempfile

import pymupdf

from resume_pdf import build


def before_skills(page):
    heading_top = page.search_for("Skills")[0].y0
    return [(block[4], block[:4]) for block in page.get_text("blocks")
            if block[1] < heading_top]


def main():
    template = (Path(__file__).parent / "examples/main.tex").read_text(encoding="utf-8")
    keep = r"\item Documentation and \href{https://example.com/portfolio}{portfolio}"
    assert template.count(keep) == 1
    optional = "".join(f"\n\\item Optional training topic {i:02}" for i in range(1, 34))
    original = template.replace(keep, keep + optional)
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        project = root / "project"
        project.mkdir()
        source = project / "main.tex"
        source.write_text(original, encoding="utf-8")
        before = build(source, root / "before.pdf")
        after = build(source, root / "after.pdf", [{"old": keep + optional, "new": keep}])
        assert source.read_text(encoding="utf-8") == original
        assert after.with_suffix(".tex").read_text(encoding="utf-8") == template
        with pymupdf.open(before) as old, pymupdf.open(after) as new:
            assert len(old) == 2 and len(new) == 1
            assert before_skills(old[0]) == before_skills(new[0])
            assert new[0].get_text().count("•") == 4
            assert [link.get("uri") for link in new[0].get_links()] == [
                "https://example.com/portfolio"]
    print("Skills-only overflow regression passed: 2 pages -> 1 page")


if __name__ == "__main__":
    main()
