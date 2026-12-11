One-page cover letter export template

Copy example.json and replace its fields with your letter and contact details.
Use one string per body paragraph. The exporter escapes LaTeX characters in
plain text and emits one self-contained TEX file alongside the PDF.

Requirements are Python 3.11+, PyMuPDF, Tectonic, and the existing résumé kit
compiler. From this folder, run:

  python export_letter.py my-letter.json --output my-letter.pdf

By default the exporter uses resume_pdf.py at the root of the kit. Pass
--compiler PATH if resume_pdf.py is located elsewhere. The template uses
Charter, the same font used in the existing résumé build.
Use an international phone number (such as +31 20 123 4567) for a dial link.

If the draft exceeds one page, the command returns exit code 2 and leaves the
input text intact. For agent-assisted editing, compile the supplied text first.
Only when it overflows, shorten repeated motivation or qualifications before
cutting evidence. Preserve the role, employer, factual claims, concrete results,
salutation, sign-off, and contact details. Recompile, inspect the full page and
return the edited prose together with the PDF/TEX so the candidate can compare.
The exporter itself does not rewrite prose or call a model.
Keep the letter's 11 pt body, spacing below the role title, and upright 10 pt contact line. Verify the A4 page, visible sign-off, and email and dial link targets.
