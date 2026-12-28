# Editable LaTeX for anonymous review

Both files now use the standard LaTeX `article` class. The local class
that previously used the Cambridge class name has been removed. The
[Journal of Law and Courts preparation rules](https://www.cambridge.org/core/journals/journal-of-law-and-courts/information/author-instructions/preparing-your-materials)
(checked 28 December 2026 UTC, Preparation of Copy and Overleaf) accept
anonymous LaTeX, PDF or Word files and offer an optional Overleaf template.
These files use the ordinary LaTeX submission route.

Extract the editable ZIP in an empty directory. With TeX Live including
latexmk, pdfLaTeX, Latin Modern, NATbib, microtype and standard table
packages, run the following from the extraction root. All generated
figure and table inputs and the formatted bibliography are included.

```sh
cd paper
latexmk -pdf -interaction=nonstopmode -halt-on-error -outdir=build constitutional-review-design-stress-test.tex
latexmk -pdf -interaction=nonstopmode -halt-on-error -outdir=build supplementary-appendix.tex
```

For an accepted article, supply the author information, confirmed disclosures
and repository footnote in the final editable version, subject to any specific
production instructions. Keep the anonymous review copy separate.
