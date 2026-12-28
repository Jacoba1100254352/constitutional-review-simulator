# UK Declaration-to-Remedy Benchmark

The endpoint is a legislative remedy enacted within 24 calendar months after
a declaration under section 4 of the Human Rights Act 1998. Count declarations
from all issuing UK domestic courts in the official Annex A register. Use one
observation per published declaration number, group related observations by
judgment and proceeding, and account for shared remedies in uncertainty
estimates. The two published editions are already known. Any comparison using
them is retrospective.

Use the declaration date where it is documented and the annex's initial date
where it serves as the best available estimate. Mark judgment-only dates and
track whether using the known date bound would change a 24-month conclusion.
Treat uncertain inclusions and outcomes as evidence gaps. Identify the lower
and upper possible share when a gap can change the answer. Treat separate
provisions already amended before the declaration as ineligible for a new
legislative remedy. Record partial amendments to eligible provisions and
separate them from a complete remedy.

Count the Royal Assent date for an Act and the date made for statutory
instruments, including remedial orders. If several instruments are necessary
for the complete remedy, use the last required enactment. Where commencement
is later, record it for a secondary comparison of when the legal change took
effect. A government commitment, draft bill, or nonlegislative measure is a
distinct event. An effective reversal before the remedy is a competing outcome.
Use the date of reversal and record later appellate rulings separately.
Follow each unresolved declaration to the earlier of its 24-month anniversary
and the observation cutoff. Record unresolved cases with incomplete follow-up
as censored, with missing outcome evidence as a separate field.

The primary benchmark compares later declarations with a simple expanding
historical rate. Use declarations from the start of the Act through July 2019
as initial reference cases and evaluate declarations from August 2019 through
July 2024, with an evaluation cutoff of 31 July 2026. For each evaluation
declaration, estimate the baseline only from earlier, eligible, resolved
24-month labels whose 24-month windows had elapsed by that declaration date.
Exclude related proceedings and instruments from its training observations.
Run the simulator on the same court scope and observation unit and document
the observation model that maps simulated events and time to this endpoint.
Score only matched and assessable events for both models. Report the omitted
population and compare binary Brier scores with paired uncertainty that keeps
related cases together, plus predicted and observed rates. The retrospective
result may reflect prior exposure of existing model parameters to aggregate
UK evidence. Freeze inputs, model, and score computation before using a future,
unexamined snapshot for a prospective check.

## Retrospective decisions for the December analysis

I recorded these decisions on 28 December 2026 after seeing the inventories,
the initial 81 dated entries and conflicting evidence about individual cases.
I know the likely direction of several corrections. This is an implementation
record for a retrospective audit, with no claim of external registration or
blind selection.

* The primary population is the numbered inventory restricted to section 4
  declarations with a live legislative issue. Show every original number.
  Exclude a nonstatutory declaration if the operative decision establishes a
  different legal power. Show the inventory-inclusive result alongside it.
  Apply the already-amended exclusion at the affected provision, including
  whether an earlier repeal left a live transitional class. A later failure
  of an appeal against the first effective reversal cannot move its date.
* Time zero is the best documented first declaration date. An initial judgment
  is a marked proxy where no better date is available. Use the same calendar
  day two years later, clamping 29 February to 28 February. Include the
  anniversary. A later amendment cannot establish an earlier success. Retain
  the last required date, including each instrument necessary to complete a
  multi-instrument response. A legal change before the anchor is recorded
  separately. Compare dates of entry into force and disclose framework-only
  responses. An appeal stay, disapplication, proposal or policy change alone
  never establishes enactment or reversal of a section 4 declaration.
* I count the repeal of an uncommenced provision that is the subject of an
  actual declaration when the whole offending provision is removed. Report
  how the estimate changes when restricted to provisions already in operation.
  This change of population tests the leverage of the migration proceeding.
  It does not assert the restoration of rights in practice.
* An earlier effective reversal is a distinct competing outcome with zero
  probability credit for observed remedy in the binary score. A competing
  event resolves the binary label, but maturity is still required for use in
  training. Tied unresolved priority or conflicting legal evidence is missing.
  Require affirmative evidence covering a full negative window. A
  documented partial follow-up through the administrative cutoff is censored.
  Treat missing coverage separately. Keep chronology and date of public
  evidence separate. Later publications can establish historical events for
  retrospective ascertainment. They cannot supply labels at earlier origins.
* Use the signed date of an instrument or delivery of an operative ruling
  to date the event. For training require the supporting linked record and
  full label to be publicly documented before the origin. I use conservative
  evidence dates tied to specific versions of annual reports or judgments.
  The first documented reference in this archive may postdate true public
  availability. For still-open cases use a report covering at least the
  anniversary. Do not extrapolate from the issuance or publication of an
  earlier report. Keep the reference set expanding as later outcomes mature.
  Exclude the entire connected component of the target through proceedings
  or common instruments. This dependence restriction uses retrospective
  linkage only for exclusion, never as a forecast feature. The comparator
  is the unweighted mean of eligible binary labels. Require a nonempty set.
* Report the declaration mean, the mean of proceeding means, and the result
  of removing each proceeding. Preserve shared instruments across proceedings
  in uncertainty calculations. Use a deterministic whole-component bootstrap
  of the binary rate and, separately, of case-level squared errors, conditional
  on the recorded forecasts. Keep forecasts fixed and report the small number
  of independent blocks. These are descriptive sensitivity intervals. Enumerate
  uncertain membership and outcomes separately. Show extreme assumptions
  about the identification of individual orders without multiplying a single
  legislative action into independent events.
* The primary prediction comparison is the mean of simulator minus historical
  binary Brier losses on the intersection of assessable cases at their origins.
  A qualifying model must emit a probability conditional on a particular
  declaration and compatible respondent population, for full legislative
  enactment by a calendar deadline before any effective reversal. Check that
  mapping before scoring. If it fails, provide historical probabilities and
  losses as diagnostics, leave paired scores and intervals unavailable and
  record the missing fields. A structural failure is a result of the audit.
  The comparison cannot be rescued by tuning a proxy to these observations.
