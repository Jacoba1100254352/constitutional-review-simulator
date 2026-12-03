# UK declarations of incompatibility

`annex-a-statuses.csv` records each declaration number in the Ministry of
Justice's two Annex A inventories. The combination of `reporting_cutoff`
and `declaration_id` identifies a row. A numbered range in the annex contributes
one row per declaration. `pdf_page` is the one-based PDF page where the entry
starts. `sources.json` records the official editions, PDF hashes, page ranges,
and category totals printed in the annex introduction.

| Reporting cutoff | Declarations | Overturned | Already amended | Remedial order | Other legislation | Various measures | Open or proposed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2025-07-31 | 63 | 13 | 5 | 11 | 16 | 1 | 17 |
| 2026-07-31 | 64 | 20 | 5 | 11 | 17 | 1 | 10 |

The dates identify the reporting periods. The CSV transcribes the **published
status**, which can incorporate information obtained after that period. For
example, the [2026 Annex A entry for declaration 48](https://assets.publishing.service.gov.uk/media/6b0013087139d256bd5d5084/47.38_Responding_to_human_rights_judgments_2025-2026_FINAL_WEB.pdf#page=57)
also cites a September 2026 appellate judgment. Use independently verified
event dates for analyses with a fixed cutoff. The two annexes overlap on
declaration numbers 1–63 and cover multiple UK domestic courts.

## Reproduction

Run `python3 scripts/uk_declaration_snapshots.py` from the repository root with
Poppler's `pdftotext` installed. It uses or downloads the exact PDFs under the
ignored `out/uk-declaration-remedy-sources/` directory, verifies their hashes,
and checks that every number occurs once per inventory and every published
category total reconciles. The check also byte-compares the derived CSV.
Use `--write` to regenerate the CSV from the same pinned editions.

## Benchmark records

Keep the published inventories as the source reconciliation layer. The event
register will link declarations to the issuing judgment, challenged provision,
appeal disposition, and the instrument addressing the incompatibility. Group
related declarations by judgment and linked remedy. Use the declaration date
when it differs from the date of the reasons. Record proposal, enactment,
and commencement separately and cite the evidence for each date. A reversal
is a separate outcome, an already-amended provision is ineligible for a new
remedy, and follow-up ends on the recorded observation cutoff. Unverified
dates require their own status.

The primary comparison will use a 24-month window and the same court population
and remedy endpoint for the observed cases, simulator, and simple historical
baseline. The two known editions support reconstruction and a retrospective
comparison. Freeze the scoring protocol and inputs before testing later,
previously unexamined observations.
