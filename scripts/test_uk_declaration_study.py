"""Calendar time, competing events and as-of data checks. No network or private cache."""
import csv
import io
import json
import unittest
from unittest.mock import patch
from copy import deepcopy
from datetime import date

from check_uk_declaration_register import check_records, load_register, verify_bytes
import uk_declaration_mapping as mapping
from uk_declaration_study import (
    anniversary, cluster_mean, cohort, compute, evidence_day, groups, iso, loss, outcome,
    paired, resample, sharp_rates, summarize, training_reason,
)


def entry(start="2024-01-01", chain="law", until="2026-07-31"):
    return {"scope": "in_scope", "anchor_date": start, "required_instruments": chain, "coverage_through": until}


def event(kind, day, instrument="law"):
    return {"event_kind": kind, "event_date": day, "instrument_id": instrument}


class ChronologyTest(unittest.TestCase):
    def test_exact_boundaries(self):
        self.assertEqual(anniversary(date(2024, 2, 29)), date(2026, 2, 28))
        self.assertEqual(anniversary(date(2019, 6, 1)), date(2021, 6, 1))
        self.assertEqual([cohort(iso(x)) for x in ("2019-07-31", "2019-08-01", "2024-07-31", "2024-08-01")],
                         ["reference", "evaluation", "evaluation", "later"])

    def test_anniversary_inclusive(self):
        for t, y in (("2026-02-28", 1), ("2026-03-01", 0)):
            self.assertEqual(outcome(entry("2024-02-29"), [event("remedy_enacted", t)]).label, y)

    def test_competing_priority(self):
        events = [event("reversed", "2025-01-10"), event("reversal_affirmed", "2026-01-15")]
        for t, y in (("2025-01-09", 1), ("2025-01-10", None), ("2025-01-11", 0)):
            result = outcome(entry(), [event("remedy_enacted", t)] + events)
            self.assertEqual(result.label, y)
        self.assertEqual(outcome(entry(), events).day, iso("2025-01-10"))
        self.assertEqual(outcome(entry(), events[1:]).status, "no_complete_change")

    def test_early_resolution_survives_censoring(self):
        r = entry("2026-01-01")
        self.assertEqual(outcome(r, []).status, "censored")
        self.assertEqual(outcome(r, [event("reversed", "2026-07-31")]).label, 0)
        self.assertEqual(outcome(r, [event("remedy_enacted", "2026-07-31")]).label, 1)
        self.assertIsNone(outcome(r, [event("remedy_enacted", "2026-08-01")]).label)

    def test_missing_is_distinct_from_full_window_and_censoring(self):
        for start in ("2024-01-01", "2025-01-01"):
            for until in ("", "2025-12-31"):
                result = outcome(entry(start, until=until), [])
                self.assertEqual((result.status, result.label), ("missing_coverage", None))
        self.assertEqual(outcome(entry(until="2026-01-01"), []).label, 0)
        self.assertEqual(outcome(entry("2028-01-01"), []).status, "not_yet_entered")

    def test_last_required_action(self):
        r = entry(chain="A B")
        first = event("remedy_enacted", "2024-06-01", "A")
        last = event("remedy_enacted", "2026-01-01", "B")
        self.assertEqual(outcome(r, [first]).label, 0)
        self.assertEqual(outcome(r, [last, first]).day, iso("2026-01-01"))
        self.assertEqual(outcome(r, [first, event("remedy_enacted", "2026-01-02", "B")]).label, 0)
        self.assertEqual(outcome(r, [first, last, event("reversed", "2025-10-01")]).status, "reversed_first")

    def test_unobserved_chain_and_known_incomplete_chain(self):
        r = entry(chain="A B", until="")
        a = event("remedy_enacted", "2024-02-01", "A")
        b = event("remedy_enacted", "2028-04-01", "B")
        self.assertEqual(outcome(r, [a]).status, "missing_coverage")
        self.assertEqual(outcome(r, [a, b]), outcome(r, [a]))
        self.assertEqual(outcome(entry(chain=""), [a]).status, "missing_chain")
        self.assertEqual(outcome(entry(chain="A B"), [a, b]).label, 0)

    def test_unknown_labels_not_zero_filled(self):
        vals = {"1": 1, "2": None, "3": 0}
        group = {"1": "1", "2": "1", "3": "3"}
        self.assertEqual(sharp_rates(vals, group), [(1/3, .25), (2/3, .5)])
        self.assertEqual(summarize(vals, group)["unassessed"], 1)
        self.assertEqual(summarize(vals, group)["rate"], .5)
        self.assertIsNone(summarize({"2": None}, group)["rate"])

    def test_nonfinal_events(self):
        for kind in ("prior_change", "framework_enacted", "partial_enacted", "policy_announced",
                     "proposal_laid", "bill_introduced", "related_ruling", "appeal_review", "related_enacted"):
            self.assertEqual(outcome(entry(), [event(kind, "2024-01-02")]).label, 0)
        self.assertIsNone(outcome(dict(entry(), scope="already_amended"), []).label)

    def test_separate_effective_date(self):
        e = [event("remedy_enacted", "2025-10-01"), event("remedy_commenced", "2026-01-02")]
        self.assertEqual(outcome(entry(), e).label, 1)
        self.assertEqual(outcome(entry(), e, endpoint="commenced").label, 0)


class AsOfTest(unittest.TestCase):
    def test_mature_and_documented(self):
        origin = iso("2026-01-01")
        self.assertEqual(training_reason(origin, entry(), 1, origin, False), "not_documented_before_origin")
        self.assertEqual(training_reason(origin, entry(), 1, iso("2025-12-31"), False), "used")
        self.assertEqual(training_reason(origin, entry(), 0, iso("2025-12-31"), True), "related")
        self.assertEqual(training_reason(origin, entry("2024-01-02"), 0, iso("2025-01-01"), False),
                         "immature")
        self.assertEqual(training_reason(origin, entry(), None, iso("2025-12-31"), False), "missing")

    def test_late_link_and_future_appeal(self):
        r = dict(entry(), support_source="report")
        rows = [dict(event("remedy_enacted", "2025-01-01"), date_source="law", link_source="link"),
                dict(event("reversed", "2027-01-01"), date_source="future", link_source="future")]
        sources = {"report": {"source_date": "2025-10-01"}, "law": {"source_date": "2025-01-01"},
                   "link": {"source_date": "2026-06-01"}}
        self.assertEqual(evidence_day(r, rows, sources), iso("2026-06-01"))
        self.assertEqual(outcome(r, rows[:1]), outcome(r, rows))

    def test_transitive_dependence(self):
        rows = {i: {"proceeding_group_id": j} for i, j in zip("12345", "11345")}
        histories = {"1": [], "2": [{"instrument_id": "A"}],
                     "3": [{"instrument_id": "A"}, {"instrument_id": "B"}],
                     "4": [{"instrument_id": "B"}], "5": []}
        for events in histories.values():
            for e in events:
                e["event_date"] = "2026-07-31"
        self.assertEqual(groups(rows, histories), dict(zip("12345", "11115")))
        histories["5"].append({"instrument_id": "B", "event_date": "2026-08-01"})
        self.assertEqual(groups(rows, histories), dict(zip("12345", "11115")))

    def test_paired_intersection_and_sign(self):
        labels = {"1": 1, "2": 0, "3": 1, "4": None}
        p = {"1": .25, "2": .25, "3": .5, "4": .25}
        b = {i: i for i in labels}
        audit = paired(labels, p, {"1": .5, "2": .25, "4": .8, "5": .8}, b)
        self.assertEqual(audit["n"], 2)
        self.assertEqual(audit["brier_difference"], ((.25 - .5625) + 0.0) / 2)
        self.assertIsNone(paired(labels, p, {}, b)["brier_difference"])
        with self.assertRaises(ValueError):
            loss(1.01, 1)

    def test_bootstrap_does_not_split_related_rows(self):
        labels = {"1": 0, "2": 1, "3": .5}
        b = {"1": "1", "2": "1", "3": "3"}
        self.assertEqual(resample(labels, b, draws=1000), [.5, .5])
        self.assertEqual(cluster_mean({"1": 1, "2": 1, "3": 0}, b), .5)
        self.assertIsNone(resample({"1": 1, "2": 0}, b))


class SimulatorMappingTest(unittest.TestCase):
    @staticmethod
    def example(index, flag):
        return dict(runIndex="1", caseIndex=str(index), scenarioKey=mapping.PRESET, jurisdiction="state",
                    reviewPeriod="1", weakFormDeclaration=flag, legislativeResponse="true",
                    timelyLegislativeResponse="false", lawEffectiveAfterReview="false",
                    legislativeResponseDelay="0.40", legislativeResponseDeadline="0.35")

    def test_distinguish_triggers(self):
        rows = [self.example(1, "true"), self.example(2, "false")]
        with patch.object(mapping, "CASES", 2), patch.object(mapping, "RUNS", 1):
            result = mapping.summarize(rows, list(rows[0]))
            self.assertEqual(result["declared"]["replies"], 1)
            self.assertEqual(result["declared"]["timely"], 0)
            self.assertEqual(result["other"]["replies"], 1)
            self.assertEqual(result["replies"], 2)
            self.assertEqual(result["declared_reply_indices"]["delay_minus_deadline"], [.05, .05])
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                mapping.summarize([rows[0], rows[0]], list(rows[0]))

    def test_new_fields_require_review(self):
        with self.assertRaisesRegex(ValueError, "new observation"):
            mapping.summarize([], ["declarationDate", "enactmentDate"])

    def test_frozen_trace(self):
        audit = json.loads(mapping.OUT.read_text())
        self.assertEqual(mapping.check_rules(), audit["trace"])
        self.assertEqual(mapping.digest(mapping.CONFIG),
                         audit["input_sha256"][mapping.CONFIG.relative_to(mapping.ROOT).as_posix()])
        self.assertFalse(audit["compatible"])
        self.assertEqual(audit["observed"]["declared"], dict(cases=3996, replies=3996, law_effective=0, timely=0))
        self.assertEqual(audit["observed"]["replies"], 4151)
        self.assertEqual(audit["observed"]["cases"], 9600)


class RegisterTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.events, cls.sources, cls.snapshots = load_register()
        cls.outputs = compute()
        cls.summary = json.loads(cls.outputs["summary.json"])

    def csv(self, name):
        return list(csv.DictReader(io.StringIO(self.outputs[name + ".csv"])))

    def test_register_rejects_corruption(self):
        for field, value in [("date_source_url", "https://invalid.example"), ("event_date", "2000-01-01"),
                             ("link_locator", ""), ("instrument_id", "invalid")]:
            events = deepcopy(self.events)
            events[1][field] = value
            with self.assertRaises(ValueError):
                check_records(list(self.rows.values()), events, self.sources, self.snapshots)
        with self.assertRaises(ValueError):
            verify_bytes(self.sources["M26"], b"changed bytes", self.events)

    def test_unreported_order_has_a_known_court(self):
        row = self.rows["9"]
        self.assertEqual(row["issuing_court"], "High Court")
        self.assertIn("Sullivan J", row["issuing_reference"])
        self.assertEqual(row["anchor_source_url"], self.sources["BLH"]["url"])
        self.assertEqual(row["order_locator"].split()[0], self.sources["BLJ"]["source_id"])
        result = next(r for r in self.csv("outcomes") if r["id"] == "9")
        self.assertEqual((result["origin"], result["exit_date"], result["evidence_date"]),
                         ("2003-02-28", "2003-09-18", "2019-10-31"))

    def test_published_and_dated_populations(self):
        self.assertEqual(self.summary["enrolled"]["declarations"], 16)
        self.assertEqual(self.summary["enrolled"]["proceedings"], 10)
        self.assertEqual(self.summary["primary"]["counts"],
                         {"enacted": 4, "no_complete_change": 9, "reversed_first": 2})
        self.assertEqual(self.summary["primary"]["enactment_ids"], ["55", "56", "57", "58"])
        self.assertEqual(self.summary["primary"]["blocks"], 9)
        self.assertEqual(self.summary["later"], {"reversed_first": 3, "censored": 3})
        self.assertEqual(self.summary["paired_comparison"]["n"], 0)
        self.assertIsNone(self.summary["paired_comparison"]["brier_difference"])

    def test_same_proceeding_rate_different_membership(self):
        changes = self.summary["inventory_comparison"]
        self.assertEqual(changes["by_proceeding"], {"49": 9, "54": 1, "58": 1})
        self.assertEqual(changes["bin_only"], ["43"])
        self.assertEqual(changes["timed_only"], ["55", "56", "57"])
        self.assertEqual(changes["both"], ["58"])

    def test_first_declaration_and_reversal(self):
        cases = {r["id"]: r for r in self.csv("outcomes")}
        self.assertEqual(cases["10"]["origin"], "2003-07-30")
        self.assertEqual(cases["10"]["exit_date"], "2004-07-22")
        self.assertEqual(cases["16"]["origin"], "2002-07-30")
        self.assertEqual(cases["16"]["terminal"], "reversed_first")
        self.assertEqual(cases["16"]["exit_date"], "2002-10-25")
        sensitivity = self.csv("training-sensitivity")
        self.assertEqual(sensitivity[1]["changed_training_ids"], "16")
        self.assertAlmostEqual(float(sensitivity[1]["brier"]), .200768518)
        self.assertEqual(len(self.csv("training-joint")), 144)

    def test_expanding_rates_by_origin(self):
        scores = self.csv("scores")
        expected = [(10, 33), (11, 37), (11, 38), (11, 39)] + [(11, 41)] * 11
        self.assertEqual([(int(r["training_successes"]), int(r["training_n"])) for r in scores], expected)
        self.assertAlmostEqual(self.summary["historical_diagnostic"]["brier"], .199267342)
        self.assertEqual(len(self.csv("training")), 15 * 64)

    def test_dated_exits_and_proxy(self):
        cases = {r["id"]: r for r in self.csv("outcomes")}
        self.assertEqual(cases["48"]["exit_date"], "2025-03-11")
        self.assertEqual(cases["54"]["outcome"], "0")
        self.assertEqual(cases["58"]["commencement_y"], "0")
        self.assertEqual(cases["58"]["latest_anchor_commencement_y"], "1")
        self.assertEqual(cases["43"]["block"], cases["41"]["block"])
        self.assertEqual(cases["49"]["block"], cases["62"]["block"])
        self.assertEqual(cases["44"]["outcome"], "0")
        self.assertEqual(cases["45"]["outcome"], "")
        self.assertEqual(cases["55"]["origin"], "2024-05-31")
        self.assertEqual(self.summary["inventory"]["after_cutoff"],
                         [["48", "2026-09-22"], ["54", "2026-10-15"], ["54", "2026-10-30"]])

    def test_proxy_and_membership_bounds(self):
        dates = self.csv("anchor-sensitivity")
        self.assertEqual(len(dates), 79)
        self.assertEqual({r["enacted"] for r in dates}, {"1"})
        self.assertEqual(len({r["baseline"] for r in dates}), 1)
        self.assertEqual(min(r["anchor"] for r in dates if r["commenced"] == "1"), "2024-06-29")
        self.assertEqual(sum(int(r["commenced"]) for r in dates), 33)
        bounds = {(r["endpoint"], r["law"], r["enrollment"]): r for r in self.csv("bounds")}
        changes = bounds["enacted", "all", "order_may_be_later"]
        self.assertAlmostEqual(float(changes["low"]), 3 / 14)
        self.assertAlmostEqual(float(changes["high"]), 4 / 15)
        self.assertEqual(float(bounds["enacted", "operating", "order_may_be_later"]["low"]), 0.)

    def test_leverage_and_retraining(self):
        results = {r["omitted"]: r for r in self.csv("leave-one-out")}
        self.assertEqual(len(results), 9)
        self.assertEqual(results["55"]["removed"], "55 56 57")
        self.assertAlmostEqual(float(results["55"]["rate"]), 1 / 12)
        self.assertEqual(float(results["49"]["rate"]), .4)
        self.assertIn("43", results["43"]["dropped_from_training"].split())
        self.assertEqual(results["55"]["historical_fixed"], results["55"]["historical_refit"])

    def test_interim_fee_waiver_and_training(self):
        steps = {r["event_kind"]: r["event_date"] for r in self.events if r["declaration_id"] == "40"}
        self.assertEqual(steps["partial_enacted"], "2020-03-11")
        self.assertEqual(steps["remedy_commenced"], "2022-06-28")
        case = self.csv("outcomes")[39]
        self.assertEqual(case["outcome"], "0")
        self.assertEqual(case["evidence_date"], "2020-12-18")
        used = [r for r in self.csv("training") if r["target"] == "44" and r["candidate"] == "40"]
        self.assertEqual(used[0]["included_y"], "0")

    def test_no_post_cutoff_influence(self):
        for k, r in self.rows.items():
            events = [e for e in self.events if e["declaration_id"] == k]
            early = [e for e in events if e["event_date"] <= "2026-07-31"]
            self.assertEqual(outcome(r, events), outcome(r, early))
            self.assertEqual(evidence_day(r, events, self.sources), evidence_day(r, early, self.sources))

    def test_scores_from_earlier_evidence_only(self):
        audit = {(r["target"], r["candidate"]): r for r in self.csv("training")}
        self.assertEqual(audit["43", "41"]["reason"], "related")
        self.assertEqual(audit["43", "38"]["reason"], "not_documented_before_origin")
        self.assertEqual(audit["47", "44"]["reason"], "not_documented_before_origin")
        self.assertEqual(audit["47", "46"]["reason"], "immature")
        self.assertEqual(audit["48", "46"]["reason"], "used")
        for r in self.csv("scores"):
            self.assertFalse(r["simulator_p"] or r["paired_difference"])
            ids = r["training_ids"].split()
            self.assertEqual(len(ids), int(r["training_n"]))
            self.assertAlmostEqual(sum(int(audit[r["id"], i]["included_y"]) for i in ids) / len(ids),
                                   float(r["historical_p"]))
            for i in ids:
                a = audit[r["id"], i]
                self.assertLess(a["evidence_date"], a["origin"])
                self.assertLessEqual(a["mature_on"], a["origin"])


if __name__ == "__main__":
    unittest.main()
