# What Counts as an Institutional Advantage in Constitutional Review?

The [article](constitutional-review-design-stress-test.tex) and
[supplement](supplementary-appendix.tex) form one submission to the
*Journal of Law and Courts*. Read the [claim table](../docs/comparative-claims.csv)
for sources, denominators and uncertainty and the [search log](../docs/comparative-search-log.md)
for the comparisons motivating the study. The [checklist](jlc-submission-checklist.md)
separates the computational checks from author review.

The article compares changing the mix of disputes with changing the set of
decisions used to evaluate a design. The 2025-term test covers only docket
composition. The registered simulation contrasts remain fixed. The
[additional audit](../docs/comparative-measurement-addendum.md) flags subsequent
choices, including the change of denominator in Figure 1. The appendix gives
the full comparisons, equations, earlier campaigns and limited range checks.

## Read or edit

Compile the [editable ZIP](TEMPLATE-SHIM-NOTICE.md) without a simulation or
network connection. The source includes the table and figure fragments, the
formatted reference list, BibTeX records and
[accessibility descriptions](accessibility-descriptions.md). The links to
evidence under `docs/` in this file refer to the replication ZIP.

## Rebuild and check

From a clean extraction of the **replication** ZIP run the following at its root.

```sh
shasum -a 256 -c SHA256SUMS
make ci
make historical-replication
make historical-scores-check historical-analysis-check historical-analysis-validation-check paper-historical-check
make paper-pdf-check
make submission-bundle
```

The first build regenerates the omitted campaign intervals and validation
cases before generating manuscript inputs. Run it before standalone paper
targets in the compact archive. Full historical regeneration additionally
rebuilds all shared dockets, streams, cases and objects. Reproduction needs
no AI service or raw SCDB files. To audit all original fields, follow the
[SCDB instructions](../data/historical/README.md). Keep the original exposure
record and forecasts intact.

In a populated checkout `make paper` and `make supplement` rebuild their
respective PDFs. `make paper-word-count`, `make paper-check` and
`make figure-placement-audit` check length, citations and placement.
`make paper-historical-check` verifies the thirteen benchmark tables and the
exploratory measurement audit. `make comparative-range-check` verifies the
validation risk sets using the validation case export. The calibration,
research-data, profile and empirical-platform checks run under `make ci`.

The local `submission/` directory contains two PDFs, the two inner ZIPs, a
combined review ZIP, an exclusions list, instructions and checksums.
`review-provenance.json` in the replication ZIP records the original and
review digests for files affected by removing repository revision IDs.
Numerical inputs, result values, code and original source hashes are preserved.
