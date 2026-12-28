# When did UK law remedy an incompatibility?

The six-page research note and the replication ZIP form a local review
packet. The event study and simulation audit are separate from the
comparative institutional experiment. Four of fifteen numbered declarations
received a complete enactment within two years, across two of nine proceedings.
The simulator has no dated, comparable forecast. The loss difference is
unavailable.

## Rebuild from an empty directory

Extract the replication ZIP into an empty directory. Run the following
from the directory containing `SHA256SUMS`. No network or original
documents are needed for this calculation. Use Python 3.11 or later with
its standard library. The Java rerun needs a JDK supporting release 21.
Typesetting uses pdfLaTeX and latexmk with Latin Modern, microtype,
booktabs, tabularx, fancyhdr, xcolor, hyperref, amsmath and geometry.
The reference environment used Python 3.15.3, OpenJDK 25 and TeX Live 2026.

```sh
shasum -a 256 -c SHA256SUMS
python3 -B scripts/check_uk_declaration_register.py
python3 -B scripts/uk_declaration_study.py
python3 -B -m unittest discover -s scripts -p 'test_uk_declaration*.py'
python3 -B scripts/check_uk_declaration_note.py
python3 -B scripts/uk_declaration_mapping.py --simulate
python3 -B scripts/build_uk_declaration_bundle.py
shasum -a 256 -c SHA256SUMS
```

The study reconstructs eleven files in memory and compares their exact
bytes. Use `--write` on a copy to regenerate them. The note check independently
reconstructs the dated training sets, case losses and table entries.
The Java check runs the validation campaign in temporary space and compares
the rule trace, counts and whole compressed export hash. Use the same JDK
for an exact export comparison. Typesetting differences across TeX versions
can be assessed with `pdftotext -layout` and page renders. The last build
writes the PDF, local archives and checksums in
`review-local/uk-declaration-remedy/`. It leaves the inputs untouched.

## Read the evidence

- [Protocol and retrospective decisions](uk-declaration-remedy-protocol.md)
  define the calendar endpoint and competing reversals. The first inventory
  ends in July 2025 and the second in July 2026. The event cutoff is 31 July
  2026. The three later events remain in the archive.
- [Case notes](../data/uk-declaration-remedy/adjudication.md) and the
  [evidence index](../data/uk-declaration-remedy/evidence-sources.csv) locate
  the judgments, orders, statutes and annual reports.
- [Results](../reports/uk-declaration-remedy/README.md) explain case-level
  scores, the dependence analysis, inclusion bounds and exploratory checks.
  The resampling seed is 20261228. The simulation seed is 20260501.
- [Claims](uk-declaration-claims.csv) link the
  [editable note](../paper/uk-declaration-remedy/uk-declaration-remedy.tex)
  to units, uncertainty and sources. The
  [search record](uk-declaration-search-log.md) describes comparisons
  and limits of access.

## Optional source checks

The [data guide](../data/uk-declaration-remedy/README.md) describes source
rights, visiting the public locators and checking separately obtained files.
With the pinned files present run the register checker with `--verify-cache`
and run `python3 -B scripts/uk_declaration_snapshots.py` with Poppler installed.
To request missing public sources from their issuers use the checker's
`--fetch` option. A changed file needs manual review. The 19 locator-only
items also require direct reading.

The comparison with [Stuart Wallace's July workbook](https://doi.org/10.5518/1931)
is optional. The [results guide](../reports/uk-declaration-remedy/README.md)
describes attribution, differing licence notices and the hash-pinned
cross-check. The workbook, original legal documents and private files are
excluded. The enclosed code verifies calculations and consistency. Some
orders still require independent legal review.
