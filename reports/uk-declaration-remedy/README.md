# What happened within two years?

The 15 eligible declarations in the 2019–24 window yielded four complete
enactments before reversal. Nine reached the anniversary without a complete
remedy and two ended in reversal. Giving each proceeding one vote yields
two of nine. Three successes concern one repeal of uncommenced provisions.

## Reading the estimates

- [All declarations](outcomes.csv) shows every inclusion, exclusion,
  dated exit, linkage group, publication date used for historical eligibility
  and original administrative status. A blank label is unknown, censored or
  ineligible as indicated by the terminal state. A zero is an observed failure
  to meet this endpoint. [Summary](summary.json) reports both weights,
  grouped resampling, inventory movements and evidence limits.
- [Definition checks](sensitivity.csv) list exactly which positive and
  excluded numbers change. [Daily date check](anchor-sensitivity.csv)
  enumerates the reported Smith window. [Bounds](bounds.csv) also allows
  the order to fall outside the window. The operating-law restriction removes
  the three migration provisions. These are assumptions about populations
  and dates, with no probability assigned to a possible date.
- [Leave one proceeding out](leave-one-out.csv) also compares retained losses
  with the historical rate re-estimated without that proceeding's entire
  linked component. For example, removing 43 also removes 41 from the
  historical training pools that used it.
- [Case scores](scores.csv) gives the expanding historical rate and binary
  Brier loss. [Eligibility audit](training.csv) lists all 960 target–candidate
  pairs, with reasons for exclusions. Revisions to six first dates change
  only number 16's reference label. [Historical alternatives](training-sensitivity.csv)
  reports individual adjustments. [Joint stress checks](training-joint.csv)
  combine retaining or dropping 9, 22, 25 and 36 with retaining, dropping or
  reversing the coding of 16 and 28. See [case notes](../../data/uk-declaration-remedy/adjudication.md)
  for the reasons. An omitted training row never becomes a negative outcome.
- [Simulator audit](simulator-audit.json) records the Java rules, export
  fields, diagnostic counts and the missing observation model. Prediction
  and difference fields are empty by design. A difference of zero would imply
  equal scores on matched predictions. No such predictions exist.
- [Optional date comparison](reference-crosscheck.json) records differences
  against a separately licensed dataset. Only matching positions and
  aggregate checks are used. No workbook is required for estimation.

## Reproduction

Run from the package or project root using Python 3.11 or later with the
standard library. The independent validation campaign also needs a JDK
with release 21 support. The December run used OpenJDK 25 and Python 3.15.3.

```sh
python3 -B scripts/check_uk_declaration_register.py
python3 -B scripts/uk_declaration_study.py
python3 -B -m unittest discover -s scripts -p 'test_uk_declaration*.py'
python3 -B scripts/uk_declaration_mapping.py --simulate
```

The study script recomputes the eleven analysis files, including the
[input and output hashes](manifest.json). It compares bytes by default.
Use `--write` to regenerate them in a working copy. The mapping script
compiles the simulator and reruns the validation campaign in temporary
storage with `--simulate`. Omitting that option checks an existing raw case
export in a populated simulator checkout. It compares the entire export
digest, so a different Java runtime or compression library can warrant a
separate inspection of the counts. The [data guide](../../data/uk-declaration-remedy/README.md)
covers the two published inventories and primary-source checks.

The optional comparison requires the July 2026 file in [Stuart Wallace's
deposit](https://doi.org/10.5518/1931). The July worksheet credits Stuart
Wallace under CC BY-NC-SA 4.0. The repository metadata displayed CC BY 4.0
when consulted. Keep the file separate and respect the applicable terms.
Supply the file as the sole argument to `scripts/uk_declaration_crosscheck.py`.
The code checks its SHA-256 before reading any dates.
