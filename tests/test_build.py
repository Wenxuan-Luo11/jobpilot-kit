import tempfile
from pathlib import Path
import unittest
from resume_pdf import build

class ValidationTests(unittest.TestCase):
    def test_missing_source(self):
        with self.assertRaisesRegex(ValueError, "Source"):
            build("missing.tex", "out.pdf")

    def test_ambiguous_edit_preserves_source(self):
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp)/"project"
            project.mkdir()
            src = project/"main.tex"
            src.write_text("same same", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "exactly once"):
                build(src, Path(temp)/"out.pdf", [{"old":"same", "new":"changed"}], engine="python")
            self.assertEqual(src.read_text(), "same same")
            self.assertFalse((Path(temp)/"out.pdf").exists())

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            src, out = Path(temp)/"main.tex", Path(temp)/"out.pdf"
            src.write_text("source")
            out.write_bytes(b"existing")
            with self.assertRaisesRegex(ValueError, "exists"):
                build(src, out)
            self.assertEqual(out.read_bytes(), b"existing")

    def test_output_inside_project(self):
        with tempfile.TemporaryDirectory() as temp:
            src=Path(temp)/"main.tex"
            src.write_text("source")
            with self.assertRaisesRegex(ValueError, "outside"):
                build(src, Path(temp)/"result.pdf")
