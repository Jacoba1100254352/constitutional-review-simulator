"""Known answers for the article's risk-set and sensitivity diagnostics."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from audit_comparative_ranges import evidence_type, summary

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1] / "paper/scripts"), *sys.path]):
    from audit_estimands import sign_patterns, summarize


class MeasurementTests(unittest.TestCase):
    def test_declaration_denominator_is_labeled_separately(self):
        profile = "uk-human-rights-doi-2025"
        self.assertIn("per declaration", evidence_type("reply_given_declaration", profile))
        self.assertIn("all cases", evidence_type("legislative_response_rate", profile))
        self.assertIn("index", evidence_type("legislative_response_credibility", profile))

    def test_resample_counts_by_whole_run(self):
        result = summary([(0, 0), (1, 1), (0, 9)], [(0, 0, 0), (1, 1, 2), (1, 2, 2)])
        self.assertAlmostEqual(float(result["pooled"]), .1)
        self.assertEqual(result["definedReplicates"], 2)
        self.assertAlmostEqual(float(result["lower"]), .975 / 19 + .025 * 2 / 11)
        self.assertAlmostEqual(float(result["upper"]), .025 / 19 + .975 * 2 / 11)
        self.assertIsNone(summary([(0, 0)], [(0,)])["pooled"])
        with self.assertRaises(ValueError):
            summary([(1, 0)], [(0,)])

    def test_different_denominators(self):
        out = summarize([0, 1, 0], [0, 1, 9])
        self.assertEqual((out["supported"], out["numerator"], out["denominator"]), (2, 1, 10))
        self.assertAlmostEqual(out["zeroFilled"], 1 / 3)
        self.assertAlmostEqual(out["eligibleMean"], 1 / 2)
        self.assertAlmostEqual(out["pooled"], 1 / 10)
        self.assertAlmostEqual(summarize([.5, .25], [2, 3], continuous=True)["pooled"], .35)

    def test_no_replies_and_observed_zero_are_distinct(self):
        empty = summarize([0, 0], [0, 0])
        self.assertEqual(empty["zeroFilled"], 0)
        self.assertIsNone(empty["eligibleMean"])
        self.assertIsNone(empty["pooled"])
        self.assertEqual(summarize([0, 0], [1, 0])["pooled"], 0)
        for args in (([.5], [0]), ([.1], [3]), ([1], []), ([0], [-1]), ([float("nan")], [1])):
            with self.assertRaises(ValueError):
                summarize(*args)

    def test_threshold_changes_are_distinct_from_opposing_practical_signs(self):
        rows = [dict(context=i, profile=j, difference=[-.01, .01, .012, -.012][j] if i == 0 else .01)
                for i in range(13) for j in range(4)]
        result = sign_patterns(rows, .01)
        self.assertEqual(result["contextsWithClassChange"], 1)
        self.assertEqual(result["contextsWithOppositeSigns"], 1)
        self.assertEqual(result["profilesWithClassChange"], 2)
        self.assertEqual(result["profilesWithOppositeSigns"], 0)
