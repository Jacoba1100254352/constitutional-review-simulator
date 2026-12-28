# Constitutional Review inputs for Cumulative Government

**28 December 2026 UTC.** For the Cumulative maintainer, the three numerical
inputs to `companion_review` remain current. Keep both historical editions
fixed. A citation update can point to the new manuscript without changing a
weight, score, row or denominator in those editions.

## Revision and interface

I compared Constitutional Review `8b29a5b` and the revised article at
`18acc17c819e5880db7483cc64e91e5157cfa461` with Cumulative's
`data/inputs/input-lock.json` and `data/edition-2026-12-28/manifest.json`
at Cumulative revision `da0bbc12b02ab769cbcfe5a5d49772a2a592f612`.
I repeated the comparison for the final review files at
`456e00fd3ecb51765af5ec7acaf03bb0e6a19057` against Cumulative
`7b2e89729e90663dc8b92acaa969e5edec043f2f`. The December edition
identifies `4401890` for this source. The three analytical exports still
match the older input lock exactly. Normalizing line endings accounts for
every byte of the difference in the December copy of the third file.

| Interface under reports | SHA-256 in Constitutional Review | Consequence |
| --- | --- | --- |
| constitutional-review-sensitivity-v1.csv | `e546fef9c3d733cd40db4ab0624267ccbbb3e9457fb2977c3c956baa396e4bcf` | Same simulation data |
| constitutional-review-sensitivity-v1-manifest.json | `7ae8f606d5372067bd720e72fd49b5ef9d779cad03d9b491b04f48936da41b61` | Same configuration, source and seed record |
| constitutional-review-validation-v1-misses.csv | `ea55c30532bed3e155895b44e378a85aa9f3132eef675a15a4cf9623d04465ea` | Same two misses. December text copy hashes to `f8debfc17c660dc65fbac7f0d8e57c068f1246079fe6c1aa707ed3e9654c291f` |

[What Counts as an Institutional Advantage in Constitutional Review?](../paper/constitutional-review-design-stress-test.tex)
supersedes the earlier *Stress-Testing Constitutional Review Design Bundles*
manuscript for current interpretation. Its SHA-256 is
`1d3fd772a9acd4c8db97baac920cb838691a35c29b9fb5303842d4b9797c0eea`.
The [supplement](../paper/supplementary-appendix.tex) at `456e00f` has SHA-256
`27458f1d014f154bd712d52417dd73c7e640caa992e42481d2da4a9f4a30f582`.
Its Figure 5 corrects the display of the 35 paired docket scores. The
score data and the article text stayed the same as at `18acc17`.
The separate [UK register and note](../docs/uk-declaration-rebuild.md)
supply no input to either Cumulative edition. The packet at
`895bbedcd783419c65a1f057fd65e0f88ea713ed` gained a court attribution
for an unreported judgment at `af979e44437375052b21bc1ae6e0391392bebd38`.
Only the UK input hashes changed in the results manifest. The dates,
outcomes and calculated estimates agree exactly across those two revisions.

The two archived manuscript hashes remain
`b36a1a4c37932aca35e728f03c4bc6b252f0daa9398ed99568baa6fc2ce95d30`
and `838c0ae1f8aa9fbfa5a398893e47585011a496233ebc66b47afb87222407de67`.
The independent inputs and results of the primary Supreme Court project
remain separate. This comparison uses the legislative project only through
the existing CSV stress input.

## Definition map

The ten matching column names in Cumulative's review-source reconciliation
identify candidates for comparison. The units below apply to Constitutional
Review only. The [accumulator](../src/main/java/courtsim/simulation/MetricsAccumulator.java)
uses all generated cases for its ordinary means. Higher or lower denotes
a value choice in this project's [display score](../src/main/java/courtsim/simulation/DirectionalScoreModel.java).

| Column or group | Unit and direction | Restriction |
| --- | --- | --- |
| `directionalScore` | Equal mean of 35 direction-adjusted components, higher | Overlapping inputs. Reweighting their mean alongside the components repeats information. |
| `legalStability`, `rightsProtection`, `democraticResponsiveness`, `independenceAccountabilityBalance`, `legitimacy` | Mean index per case, higher | Synthetic case scores, each with its own assigned rule |
| `partisanAlignment`, `constitutionalConflict` | Mean index per case, lower | Different from a vote share or a count of disputes |
| `shadowDocketAbuse` | Mean irregularity penalty per case, lower | Includes procedural rules. Reason-giving conditional on orders has a separate denominator. |
| `reversalRate` | Merits invalidations per reviewed case, lower | No appellate reversal is required. `meritsInvalidationRate` uses the same numerator per merits review. The paired comparison switches sign in 47 of 52 cells. |
| `totalInstitutionalCost`, `implementationComplexity` | Additional companion indices per case, lower cost preferred | Complexity already has weight 0.17 in total cost. The total also includes direct court cost (0.25), upstream screening (0.20), strain (0.20) and delay cost (0.18). Units are neither currency nor days. |

For adaptive uses keep these distinctions.

- `timeToReview` shares inputs across designs on the historical grid. The 52
  exact zero differences cannot estimate the speed of a reform.
- `legislativeResponseRate` counts replies per generated case. A reply can
  arise without a declaration. Credibility is an index. Mean delay and
  timely share condition on replies and use internal scales. The separate
  UK event study contributes no calibrated enactment probability.
- In the original means, empty runs contribute zero for conditional rates.
  The [additional evidence](../reports/comparative-measurement/) separates
  eligible runs, pooled events and common support. In sparse cells up to
  119 of 120 runs have no emergency orders.
- The [source diagnostics](../reports/comparative-measurement/source-risk-sets.csv)
  distinguish the presence of a named preset from the legacy fallback to
  pooled data. Use the validation campaign for the 41 checks. The CJEU
  compliance and French QPC misses persist. The extra conditional UK reply
  row is a mechanism check. It adds no validation target.
- The four alternative docket profiles are stress inputs. The inconclusive
  66-dispute category check cannot estimate judicial outcomes, legislative
  responses or the merits of Cumulative's preferred design.

The [claim table](../docs/comparative-claims.csv) and
[diagnostic addendum](../docs/comparative-measurement-addendum.md) identify
the added analysis. No Java rule, historical result, comparative configuration
or Cumulative file changed to produce it. Archive-only revision labels in the
anonymous review ZIP are documented in that ZIP's provenance record. Use the
source-tree digests above for reconciliation.
