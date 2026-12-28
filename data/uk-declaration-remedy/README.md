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

## Reading the dated register

Start with the [protocol](../../docs/uk-declaration-remedy-protocol.md) and
[case decisions](adjudication.md). The inventories above remain unedited.
The three linked tables record a retrospective reading of public evidence.

* `declarations.csv` retains each number once, including ineligible cases.
  `judgment_group_id` links declarations from one judgment. A broader
  `proceeding_group_id` also joins both Dillon judgments. `case_label` is a
  short index. `order_locator` gives the provision source, using the codes
  in `evidence-sources.csv`. Some early orders are available here only
  through the Ministry's description. `date_locator` supports the anchor.
  `draft_anchor_date` preserves the starting chronology. A ruling fixing
  relief takes priority over a judgment offering reasons. For judgment proxies 5 and 13 the later appellate date bounds the
  initial order. For 58 the upper date assumes the Ministry's stated reporting
  window. See the separate test of enrollment outside it.
* `scope` records statutory eligibility and special treatment of transitional
  or uncommenced law. `support_source` and `support_locator` identify the
  historical evidence used to establish the label. `coverage_through`
  limits negative follow-up to the stated report period. An annual edition
  can document an event beyond that date. Its publication date is a separate
  restriction on training. `required_instruments` lists the whole known
  legislative chain, with space-separated identifiers. An empty field
  provides no affirmative evidence of a remedy or its absence.
* `events.csv` retains the original event types, adds separately identified
  prior changes, partial and related actions, proposals, appeals, policy
  announcements, reasons issued separately from judgment and a later declaration
  on appeal. The adjudication record explains corrections. It is a
  focused event history, not an exhaustive docket of every filing. Use
  `date_source` and `date_locator` for timing and `link_source` and
  `link_locator` for the connection to a declaration. A page or judgment
  can supply both facts. Two locators do not imply independent witnesses.
  The same `instrument_id` denotes the same law across rows. Enabling Acts,
  subordinate legislation and commencement remain distinguishable.
* `evidence-sources.csv` lists annual reports (M19 through M26), decisions,
  instruments and explanatory material. PDF locators count from page one
  of the file. Judgment numbers are paragraph references. The source date
  is publication for a report, delivery for a decision, assent for an Act
  or making for an instrument. For UTTL the source date points to publication
  of the reasons, eight days after the judgment. A locator-only entry points to a named
  record without asserting a byte-stable copy. Those entries and undated
  memoranda do not supply stand-alone public availability dates.

## Verification and rights

From the project root, run `python3 -B scripts/check_uk_declaration_register.py`
for an offline check. With the pinned copies, add `--verify-cache` to verify
SHA-256, judgment XML delivery dates, instrument dates and SI commencement.
`--fetch` requests missing pinned copies from their named public sources.
It refuses changed bytes. A changed online representation needs review.
The commands above for the two inventories also require Poppler. None of
these mechanical checks provides an independent legal opinion.

The tables contain research coding, factual metadata, identifiers, brief
locators and links. Reacquire underlying material from the issuers subject
to their terms. The [Ministry collection](https://www.gov.uk/government/collections/human-rights-the-governments-response-to-human-rights-judgments)
and [legislation](https://www.legislation.gov.uk/) identify Crown material.
Respect separate terms for [Find Case Law](https://caselaw.nationalarchives.gov.uk/terms-of-use),
other court publications, parliamentary materials and third-party rights.
No judgment texts, Ministry PDFs, legislation XML, licensed comparison
workbooks or restricted caches are redistributed. Keep the local cache
under ignored `out/uk-declaration-remedy-sources/`. See also the statutory
[text of section 4](https://www.legislation.gov.uk/ukpga/1998/42/section/4).
