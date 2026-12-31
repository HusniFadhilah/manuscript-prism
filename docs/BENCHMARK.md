# Evaluation

## Synthetic error benchmark

Generated fictional manuscripts with planted errors and known ground truth; one third have no error; every fourth
is Indonesian. Ten rules. 300 documents per seed.

| Run | Clean documents with a false alarm | Precision | Recall |
|---|---|---|---|
| First run, seed 7 | 0 / 100 | 1.000 | 0.86 (Indonesian 0.70) |
| After fixes, seed 7 | 0 / 100 | 1.000 | 0.980 |
| After fixes, seed 101 (`benchmarks/results-synthetic.json`) | 0 / 100 | 1.000 | 0.982 |

Weakest rule at seed 101: `sample_size_conflict`, recall 0.72.

**Read these as an upper bound.** The same author wrote the generator and the rules, the fixes were made after
seeing the first run's misses, and seed 101 draws from the same templates. These figures say little about real
manuscripts and support no comparison with other tools.

## Real article check

Six open-access PLOS ONE / PLOS Digital Health PDFs (machine-learning profile, offline references), used only for
testing and not redistributed: 10.1371/journal.pone.0301240, journal.pdig.0000536, journal.pone.0299932,
journal.pone.0309751, journal.pone.0292359, journal.pone.0322620.

The first pass produced 97 findings, many of them artefacts: merged words, DOIs cut at line breaks, a banner read
as the title, false duplicate references, sidebar text mixed into the body. After fixes to extraction and rules the
same files produce 57. The fixes were tuned on these six files, so this is not an independent result, and the
remaining findings were not all adjudicated by hand, so **no precision figure is claimed**. Known remaining
problems include captions or tables that are not recognised (leading to "missing caption" or "table mismatch"
items) and imperfect sidebar handling.

## Still needed

An independently annotated set of real manuscripts across disciplines, file formats and both languages.
