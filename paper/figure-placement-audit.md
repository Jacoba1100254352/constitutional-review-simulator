# Figure and Float Placement Audit

Compiled PDF audited: `paper/constitutional-review-design-stress-test.pdf`.

This audit checks rendered pages, not just LaTeX source. It flags figure or table pages that leave excessive vertical whitespace after trimming normal margins. Final text-only pages, such as a short references tail, are noted but not treated as figure-placement defects.

## Summary

- Pages audited: 13
- Pages with figure/table captions: 4, 5, 6, 7, 9
- Severe figure/table whitespace findings: 0
- Figure/table whitespace warnings: 0

## Placement Map

| Page | Figure/table material | Nearby references | Vertical used | Top blank | Bottom blank | Assessment |
| --- | --- | --- | ---: | ---: | ---: | --- |
| 3 | - | Table 1 | 86.6% | 4.8% | 8.5% | OK |
| 4 | Table 1 | - | 86.4% | 4.7% | 8.9% | OK |
| 5 | Figure 1 | Figure 1 | 86.5% | 4.8% | 8.6% | OK |
| 6 | Table 2 | Table 2, Table 3 | 86.7% | 4.8% | 8.5% | OK |
| 7 | Table 3 | - | 86.6% | 4.7% | 8.6% | OK |
| 8 | - | Table 4 | 84.6% | 4.8% | 10.5% | OK |
| 9 | Table 4 | - | 86.0% | 4.8% | 9.2% | OK |
| 13 | - | - | 34.7% | 4.8% | 60.5% | OK: final references page, not figure-driven |

## Reading Notes

- The page map identifies both the numbered captions and mentions in running text.
- Rendered text and figure density provide a screen for avoidable gaps. A final references page can legitimately end early.
- Re-run `make figure-placement-audit` after changing generated figures, captions, table widths, or float placement.
