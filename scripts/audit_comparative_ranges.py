"""Describe eligible populations and run uncertainty without retuning legacy calibration."""
import argparse
import csv
import gzip
import hashlib
import io
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
import random
import re

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/comparative-measurement"
CAMPAIGNS = ("campaign-v0", "paired-import-v1", "sensitivity-v1", "validation-v1")
SEED = 20261228
REPS = 2000

# Each tuple is the case-level numerator and the corresponding risk set.
# For two constructed indices the numerator is a sum of rounded index values.
FIELDS = {
    "statute_nullification_rate": ("statuteNullifications", "statuteDispositions"),
    "intake_acceptance_rate": ("reviewed", "intakeFilings"),
    "invalidation_legislative_response_rate": ("replyAfterInvalidation", "meritsInvalidated"),
    "invalidation_legislative_reenactment_rate": ("reenactmentAfterInvalidation", "meritsInvalidated"),
    "override_rate": ("overrideUsed", "invalidated"),
    "emergency_relief_rate": ("emergencyReliefGranted", "emergencyOrder"),
    "emergency_reason_giving_rate": ("explainedOrders", "emergencyOrder"),
    "emergency_public_disagreement_rate": ("publicDisagreement", "emergencyOrder"),
    "merits_invalidation_rate": ("meritsInvalidated", "meritsReview"),
    "suspended_declaration_rate": ("suspendedDeclaration", "cases"),
    "legislative_response_rate": ("legislativeResponse", "cases"),
    "legislative_response_credibility": ("legislativeResponseCredibility", "cases"),
    "case_selection_access": ("caseSelectionAccess", "cases"),
    "compliance_rate": ("complied", "cases"),
    "preliminary_reference_rate": ("preliminaryReferenceRoute", "cases"),
    "appeal_route_rate": ("appealRoute", "cases"),
    "direct_action_rate": ("directActionRoute", "cases"),
    "reply_given_declaration": ("replyAfterDeclaration", "weakFormDeclaration"),
}
INDICES = ("legislativeResponseCredibility", "caseSelectionAccess")
FLAGS = ("meritsInvalidated", "invalidated", "overrideUsed", "reviewed", "meritsReview",
         "legislativeResponse", "legislativeReenactment", "emergencyOrder", "emergencyReliefGranted",
         "reasonsGiven", "publicDisagreement", "suspendedDeclaration", "weakFormDeclaration",
         "complied", "preliminaryReferenceRoute", "appealRoute", "directActionRoute")


def read(path):
    with path.open(newline="", encoding="utf-8") as source:
        return list(csv.DictReader(source, strict=True))


def blocks(path):
    by_design = defaultdict(lambda: defaultdict(Counter))
    seen = set()
    with gzip.open(path, "rt", encoding="utf-8", newline="") as raw:
        for row in csv.DictReader(raw, strict=True):
            design, run = row["scenarioKey"], int(row["runIndex"])
            key = (design, run, row["caseIndex"])
            if key in seen or any(row[k] not in ("true", "false") for k in FLAGS):
                raise ValueError("duplicate or incomplete validation record")
            seen.add(key)
            b = by_design[design][run]
            b["cases"] += 1
            b["doctrine_mix." + row["doctrineArea"]] += 1
            for name in FLAGS:
                b[name] += (row[name] == "true")
            for name in ("statuteNullifications", "statuteDispositions", "intakeFilings"):
                b[name] += int(row[name])
            for name in INDICES:
                b[name] += float(row[name])
            b["explainedOrders"] += row["emergencyOrder"] == row["reasonsGiven"] == "true"
            b["replyAfterInvalidation"] += row["meritsInvalidated"] == row["legislativeResponse"] == "true"
            b["reenactmentAfterInvalidation"] += row["meritsInvalidated"] == row["legislativeReenactment"] == "true"
            b["replyAfterDeclaration"] += row["weakFormDeclaration"] == row["legislativeResponse"] == "true"
    if len(by_design) != 8 or any(set(runs) != set(range(1, 121)) or
                                  any(b["cases"] != 80 for b in runs.values()) for runs in by_design.values()):
        raise ValueError("expected eight designs by 120 runs of 80 cases")
    return {d: [runs[i] for i in sorted(runs)] for d, runs in by_design.items()}


def percentile(sorted_values, p):
    pos = p * (len(sorted_values) - 1)
    lo = math.floor(pos)
    return sorted_values[lo] + (pos - lo) * (sorted_values[math.ceil(pos)] - sorted_values[lo])


def summary(pairs, draws):
    nums, dens = zip(*pairs)
    n, d = sum(nums), sum(dens)
    if any(a < 0 or a > b or not math.isfinite(a) for a, b in pairs):
        raise ValueError("inconsistent numerator and denominator")
    estimates = []
    for draw in draws:
        exposure = sum(dens[i] for i in draw)
        if exposure:
            estimates.append(sum(nums[i] for i in draw) / exposure)
    estimates.sort()

    def rounded(x):
        return f"{x:.8f}"
    return dict(numerator=n if isinstance(n, int) else round(n, 4), eligible=d,
                runs=len(pairs), emptyRuns=dens.count(0), pooled=rounded(n / d) if d else None,
                lower=rounded(percentile(estimates, .025)) if estimates else None,
                upper=rounded(percentile(estimates, .975)) if estimates else None,
                definedReplicates=len(estimates))


def evidence_type(key, profile):
    if key in ("case_selection_access", "legislative_response_credibility"):
        return "proxy: mean index from rounded case scores"
    if profile == "uk-human-rights-doi-2025" and key == "legislative_response_rate":
        return "proxy: generic reply among all cases"
    if key == "reply_given_declaration":
        return "mechanism check: generic reply per declaration, enactment unobserved"
    if key == "compliance_rate":
        return "proxy: simulated compliance versus implementation study"
    if profile.startswith(("germany-", "south-africa-", "echr-")) and key == "intake_acceptance_rate":
        return "proxy: intake and source dispositions differ"
    if key.startswith("doctrine_mix."):
        return "exposed category share: overlapping source windows"
    return "event ratio: check source scope and units separately"


def encode(rows):
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode()


def outputs():
    def report(name):
        return ROOT / "reports" / ("constitutional-review-" + name)
    mapping = ROOT / "src/main/java/courtsim/experiment/CampaignCalibrationEvaluator.java"
    scenarios = dict(re.findall(r'Map.entry\("([^"]+)", "([^"]+)"\)', mapping.read_text()))
    targets = report("validation-v1-calibration.csv")
    raw = report("validation-v1-cases.csv.gz")
    data = blocks(raw)
    rng = random.Random(SEED)
    draws = [[rng.randrange(120) for _ in range(120)] for _ in range(REPS)]
    files = [report(c + ".csv") for c in CAMPAIGNS]
    available = {name: {r["scenarioKey"] for r in read(p)} for name, p in zip(CAMPAIGNS, files)}
    rows = [r for r in read(targets) if r["useForValidation"] == "true"]
    if len(rows) != 41 or set(data) != available["validation-v1"]:
        raise ValueError("unexpected range population")
    rows.append(dict(profileKey="uk-human-rights-doi-2025", targetKey="reply_given_declaration",
                     timePeriod="diagnostic only"))
    audit = []
    for r in rows:
        profile, key = r["profileKey"], r["targetKey"]
        scenario = scenarios[profile]
        num, den = (key, "cases") if key.startswith("doctrine_mix.") else FIELDS[key]
        pairs = [(b[num], b[den]) for b in data[scenario]]
        if key.startswith("doctrine_mix.") and not sum(n for n, _ in pairs):
            raise ValueError(f"unmatched doctrine {key}")
        stats = summary(pairs, draws)
        if key != "reply_given_declaration":
            # One aggregate CampaignRow per preset in the validation campaign.
            # The evaluator's case weighting is over these rows, not over run-specific rates.
            check = float(stats["pooled"])
            tolerance = .001 if num in INDICES else .00050001
            if abs(check - float(r["modelObservedValue"])) > tolerance:
                raise ValueError(f"unreconciled validation value: {key}")
        audit.append(dict(profile=profile, period=r["timePeriod"], target=key, preset=scenario,
                          interpretation=evidence_type(key, profile), sourceN=r.get("targetN"),
                          legacyEstimate=r.get("modelObservedValue"), legacyN=r.get("n"),
                          legacyWithin=r.get("withinTarget"), numeratorField=num, denominatorField=den,
                          **stats,
                          **{c: "present" if scenario in a else "not run" for c, a in available.items()}))
    content = encode(audit)

    def sha(path):
        with path.open("rb") as handle:
            return hashlib.file_digest(handle, "sha256").hexdigest()
    inputs = [*files, targets, raw, mapping, Path(__file__).resolve()]
    manifest = dict(estimand="ratio of summed counts, resampling full runs within validation preset",
                    seed=SEED, replicates=REPS, method="linear percentile at .025 and .975",
                    hashes={p.relative_to(ROOT).as_posix(): sha(p) for p in inputs},
                    outputSha256=hashlib.sha256(content).hexdigest())
    return {"source-risk-sets.csv": content,
            "source-risk-sets.json": (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    for name, content in outputs().items():
        if args.write:
            OUT.mkdir(exist_ok=True)
            (OUT / name).write_bytes(content)
        elif (OUT / name).read_bytes() != content:
            raise SystemExit("Outdated source diagnostics: " + name)
    print("Reconciled 41 legacy ranges and the separate declaration trigger check.")
