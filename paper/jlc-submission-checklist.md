# Journal of Law and Courts review checklist

**What Counts as an Institutional Advantage in Constitutional Review?** is a
Research Article. I checked Cambridge's [preparation rules](https://www.cambridge.org/core/journals/journal-of-law-and-courts/information/author-instructions/preparing-your-materials),
[submission instructions](https://www.cambridge.org/core/journals/journal-of-law-and-courts/information/author-instructions/submitting-your-materials)
and [research transparency policy](https://www.cambridge.org/core/journals/journal-of-law-and-courts/information/journal-policies/research-transparency)
on 28 December 2026 UTC. File checks and author declarations have different owners.

## Review files

- Use the anonymous PDF or editable LaTeX for review. Both documents build
  with the standard article class. The Cambridge template is optional.
  [Editable build](TEMPLATE-SHIM-NOTICE.md) gives both commands.
- Check the 10,000-word ceiling, first-person exposition, Chicago 17
  author-date references, chronological grouped citations and alphabetical
  bibliography. Check citations against the [search record](../docs/comparative-search-log.md).
  The article supplies the references for both documents.
- Check [estimates and limitations](../docs/comparative-claims.csv) against
  the full appendix. Keep the inconclusive docket test, the exposure audit,
  original signed contrasts, empty opportunities, unfavorable differences,
  missed diagnostic bands and unsupported timing comparison visible.
  The December denominator checks are exploratory.
- Review consecutively numbered figures and tables near first discussion.
  Check [placement](figure-placement-audit.md), labels, grayscale legibility,
  contrast, and [descriptions](accessibility-descriptions.md) for both documents.
  Text descriptions supplement the figures. These files have no PDF/UA certification.
- Keep the AI disclosure before references, the analysis description in the
  methods and the programming credit in each figure caption.
- Check PDFs for author information, annotations and absolute paths. Check
  the ZIPs for personal identifiers, private caches, keys, logs, repository
  metadata and companion data. The replication ZIP records the provenance
  of its anonymized revision labels. A public working paper or source tree
  may still be discoverable by searching the title or results.

## Replication

Run the checks in a fresh replication extraction. The two commands below
regenerate the earlier validation campaigns and the paper, then the historical
grid and its independent computational checks. The second command is longer.

```sh
shasum -a 256 -c SHA256SUMS
make ci
make historical-replication
make historical-scores-check historical-analysis-check historical-analysis-validation-check paper-historical-check
make paper-pdf-check
make submission-bundle
```

Compare regenerated scientific outputs against the supplied digests. Verify
the separate editable ZIP by compiling both PDFs and comparing their text and
figures. The frozen scores use the shipped derivatives. The audit of *all*
original SCDB fields requires the two separately distributed archives.
[Acquisition and verification](../data/historical/README.md) identify the
exact inputs. Preserve the original training vintage and the first evaluation.

## Author decisions before submission

- Review the accuracy, originality and interpretation of the entire article,
  supplement, references, code, AI-assisted text and plots. Confirm authorship,
  contributions, affiliations, prior dissemination, exclusive submission,
  related work, financial support, ethics and competing interests.
  The declarations in the draft await that review.
- Supply a separate title page with all authors, affiliations, corresponding
  author details, ORCID and confirmed competing interests for everyone.
  Confirm the corresponding author's Editorial Manager account.
- Check rights for input to each AI service and for dissemination. Confirm the
  tools, versions, dates, access arrangements, terms, modifications and
  permission to use the stated inputs in the disclosure. Verify the SCDB
  derivatives, imported stress data and any third-party material. Keep
  source copies outside the review packet. Tell the editor **at submission**
  about restrictions on public replication, including any need for an
  exception. Explain access, code and the original-field check.
- Authorize submission separately. The packet is for local review.

## Acceptance and final files

Supply final editable files with author details, the title-page repository
footnote, the public data statement and separate high-resolution figures.
JLC normally requires public replication materials on **JLC Dataverse by
transmission of the final files**. Even where another repository supplies
part of the data, provide the required Dataverse record. Arrange any exception
with the editor. Include the verified inputs, code and results sufficient to
replicate all analyses, including the regenerated large files where permitted
and needed. A deposit requires separate authorization.
