# Which cases count?

These post-estimate checks supplement the frozen historical study and
original validation exercise. The analytical contract and publication
addendum are under `docs/`. Rebuild from the replication root with Python
3.11 or newer. No additional libraries are required.

| File | Unit and interpretation |
| --- | --- |
| `grid.csv` | One row per base component. Hold each of 13 contexts fixed and compare the four profiles, then hold each of four profiles fixed and compare 13 contexts. A class change includes entering or leaving the interval [−0.01, 0.01]. Opposite signs require both material directions. |
| `risk-sets.csv` | Design by profile by context by measure. The denominator sums exposure across 120 runs. Numerator is an event count or a sum of index or delay values. Eligible means weight nonempty runs equally. Pooled values weight exposures equally. Blank means undefined. |
| `paired-support.csv` | Conditional or variable-denominator contrasts. The first estimate and bounds retain the published 2,000-draw paired-run intervals. The common-run column uses runs with support under both designs, without matching each event or attaching the original interval to the new mean. |
| `checks.json` | Fixed-prediction label perturbations, per-design totals, differences in pooled invalidations by risk set and pairwise preference switches across the grid. Totals are arithmetic checks across the fixed grid. |
| `source-risk-sets.csv` | 41 validation rows plus a separate reply trigger check. Only the validation preset contributes estimates. Other campaign columns identify whether that preset ran. No unnamed pooling across designs. |
| `manifest.json`, `source-risk-sets.json` | Script, input and output hashes. The generated support table lives under `paper/tables/`. |

`make paper-historical-check` compares all historical tables and the new
diagnostics with the retained run export. Use
`python3 -B paper/scripts/audit_estimands.py --write` to regenerate the
diagnostics. Run `make validation-check comparative-range-check` to generate
the omitted validation cases and check the source audit. To regenerate that
audit use `python3 -B scripts/audit_comparative_ranges.py --write`.

## Reading source comparisons

The legacy calibration evaluator returns all campaign cases when a mapped
preset is absent. None of the 41 validation comparisons has its named
preset in the baseline, imported or sensitivity campaigns. Treat each such
result as **not run**. The eight presets are present in the separate
validation campaign. Its old point estimates and flags are retained for
comparison. Each preset has one aggregate row. Its event ratios agree to
rounding with pooled eligible counts. Some reported sample sizes count
all cases. The original intervals can therefore
misrepresent the support and precision of a conditional rate.

For the new audit, sum eligible outcomes and exposures, then divide. Resample
120 entire validation runs with replacement 2,000 times using the same
index matrix for all metrics (Python random.Random seed 20261228). Use
linearly interpolated 2.5 and 97.5 percentiles. Skip a replicate with no
exposure and disclose the number defined. These intervals describe simulation
noise only. Two constructed indices sum case values rounded to three decimal
places. An in-range value cannot resolve differences in populations, units,
implementation definitions or follow-up. Consult the versioned source-observation
matrix for those differences. The UK trigger diagnostic uses simulated flags
only. There are no companion-study observations in this archive.
