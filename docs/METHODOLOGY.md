# Methodology

## Verification states

Verified states come from a check that can be repeated: a string or arithmetic fact inside the manuscript, a
recomputation from reported statistics, or a match with an external record. Everything else is a **candidate**
or **needs review**. Only verified findings can be critical. Severity describes the possible consequence, not the
probability that the finding is right.

## Numbers

Values are extracted with patterns for English and Indonesian wording and number formats. Percentages are compared
with their fraction allowing for rounding. Totals are compared only where the wording or table layout states a
total. Untraced abstract values are candidates. If a referenced table could not be read, they are grouped into one
"needs review" item instead of being reported as missing. Figures are not read.

## Statistics

p is recomputed with SciPy from t, F, χ², z or r and the degrees of freedom, using the rounding range of the
reported statistic. Two-tailed tests are assumed for t, z and r; a one-tailed test or a multiplicity correction
will appear as a mismatch and must be judged by the author. Raw data are never re-analysed.

## References

A DOI lookup comes first; approximate bibliographic search is used only without a resolvable DOI. The match method
and uncertainty are shown. "Not found" means not found in the services queried, never that a reference is
fabricated. Retraction and correction flags come from Crossref metadata, which may be incomplete; a flag is a
prompt to check how the work is cited and implies no misconduct. Lookups are limited to 150 references per run.

## Structure and method

Keyword and heading heuristics per research profile. "Not identified" can mean the information is worded in a way
the rules do not recognise. The checks are not an implementation of CONSORT, PRISMA, STROBE or any other
reporting guideline, and do not replace one.

## Extraction limits

- PDF is the least reliable input. Only ruled tables are detected; side columns, captions and reading order can be
  misread; equations and figures are not analysed. Prefer DOCX or LaTeX.
- OCR output can contain wrong characters and digits; verify every number from an OCR page.
- Absence of findings is not evidence of correctness.
