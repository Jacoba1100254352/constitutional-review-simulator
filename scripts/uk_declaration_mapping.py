"""Audit the existing UK preset against the declaration-to-enactment contract."""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

from check_uk_declaration_register import ROOT, require

SEED = 20260501
RUNS = 120
CASES = 80
PRESET = "uk-supreme-court"
OUT = ROOT / "reports/uk-declaration-remedy/simulator-audit.json"
EXPORT = "constitutional-review-validation-v1-cases.csv.gz"
CONFIG = ROOT / "config/calibration/uk-human-rights-doi-2025.csv"
SOURCE = ROOT / "src/main/java/courtsim/institution"
RULES = {
    "DesignConfiguration.java": [
        "sourceLegislativeResponseCredibilityMultiplier()", "UK_SUPREME_COURT ? 0.64 : 1.0",
        "case UK_SUPREME_COURT -> 0.25", "UK_SUPREME_COURT ? -0.16 : 0.0",
        "UK_SUPREME_COURT ? 0.24 : 0.35"],
    "PostDecisionResponseModel.java": [
        "boolean responseTrigger = weakFormDeclaration", "base += 0.12;",
        "configuration.sourceLegislativeResponseScoreAdjustment()",
        "return responseScore + random.nextDouble() * 0.20 > 0.55;", "return Values.clamp01(delay);"],
    "ConstitutionalReviewProcess.java": [
        "boolean weakFormDeclaration = configuration.reviewMechanism() == ReviewMechanism.WEAK_FORM_REVIEW",
        "legislativeResponseDelay <= legislativeResponseDeadline;", "lawEffective = !legislativeResponse;"],
}
# A schema change is a prompt to re-examine the endpoint, never automatic evidence
# that a field now has the necessary legal meaning.
GAPS = {
    "population": "One UK Supreme Court preset uses synthetic federal/state jurisdictions. "
                  "The inventory covers multiple UK domestic courts.",
    "unit": "A case flag supplies neither a numbered order nor separate adjudicated provisions.",
    "response": "A triggered reply has no linked Act or SI, provision, completeness or last-instrument test.",
    "clock": "Review periods and dimensionless delay and deadline indices lack a calendar origin or conversion.",
    "competing_exit": "No effective appellate reversal date for the declaration.",
    "forecast": "No as-of-origin probability for completion before reversal by the second anniversary.",
}
CANDIDATES = {"declarationId", "orderId", "issuingCourt", "orderProvision", "instrumentId",
              "enactmentDate", "assentDate", "instrumentMadeDate", "commencementDate",
              "lastRequiredInstrument", "declarationDate", "reversalDate", "remedyProbability24Months"}


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def check_rules():
    observed = {}
    for filename, rules in RULES.items():
        file = SOURCE / filename
        lines = file.read_text().splitlines()
        positions = []
        for term in rules:
            hits = [i for i, line in enumerate(lines, 1) if term in line]
            require(len(hits) == 1, f"Reassess response rule in {filename}: {term}")
            positions.append(hits[0])
        observed[file.relative_to(ROOT).as_posix()] = dict(sha256=digest(file), lines=positions)
    return observed


def binary(row, field):
    require(row[field] in {"true", "false"}, f"Unrecognized value for {field}")
    return row[field] == "true"


def summarize(rows, fields):
    require(fields and not set(fields).intersection(CANDIDATES), "Review the new observation fields")
    declared, other = Counter(), Counter()
    jurisdictions, periods, counts = Counter(), Counter(), Counter()
    deadlines, delays, margins = [], [], []
    pairs = set()
    for row in rows:
        if row["scenarioKey"] != PRESET:
            continue
        key = (int(row["runIndex"]), int(row["caseIndex"]))
        require(key not in pairs, "Duplicate simulated observation")
        pairs.add(key)
        counts[key[0]] += 1
        jurisdictions[row["jurisdiction"]] += 1
        periods[row["reviewPeriod"]] += 1
        flag = binary(row, "weakFormDeclaration")
        reply = binary(row, "legislativeResponse")
        timely = binary(row, "timelyLegislativeResponse")
        effective = binary(row, "lawEffectiveAfterReview")
        require(not timely or reply, "Timely response without a reply")
        target = declared if flag else other
        target.update(cases=1, replies=int(reply), timely=int(timely), law_effective=int(effective))
        if flag:
            require(effective == (not reply), "Changed treatment of a declaration")
            if reply:
                delay, deadline = (float(row["legislativeResponse" + x]) for x in ("Delay", "Deadline"))
                require(0 <= delay <= 1 and 0 <= deadline <= 1, "Delay or deadline outside index")
                delays.append(delay)
                deadlines.append(deadline)
                margins.append(round(delay - deadline, 3))
    require(len(counts) == RUNS and set(counts.values()) == {CASES}, "Unexpected validation grid")
    require(delays and declared["cases"] and other["cases"], "No comparable UK preset events")
    return dict(cases=len(pairs), jurisdictions=dict(jurisdictions), review_periods=dict(periods),
                declared=dict(declared), other=dict(other), replies=declared["replies"] + other["replies"],
                declared_reply_indices={key: [min(seq), max(seq)] for key, seq in
                                        [("delay", delays), ("deadline", deadlines),
                                         ("delay_minus_deadline", margins)]})


def run_campaign(where):
    classes = where / "classes"
    classes.mkdir()
    files = sorted((ROOT / "src/main/java").rglob("*.java"))
    subprocess.run(["javac", "--release", "21", "-d", str(classes), *map(str, files)],
                   check=True, cwd=ROOT)
    command = ["java", "-Dcourtsim.javaRelease=21", "-cp", str(classes), "courtsim.Main",
               "--campaign", "validation", "--runs", str(RUNS), "--cases", str(CASES),
               "--seed", str(SEED), "--output-dir", str(where / "reports")]
    subprocess.run(command, check=True, cwd=ROOT, stdout=subprocess.DEVNULL)
    return where / "reports" / EXPORT


def audit(raw):
    with gzip.open(raw, "rt", encoding="utf-8", newline="") as source:
        reader = csv.DictReader(source)
        fields = reader.fieldnames
        counts = summarize(reader, fields)
    with CONFIG.open(encoding="utf-8", newline="") as stream:
        calibration = {r["targetKey"]: [int(r["n"]), float(r["observedValue"])] for r in csv.DictReader(stream)}
    require(calibration == {"legislative_response_rate": [63, 0.4444],
                            "legislative_response_credibility": [63, 0.4286]}, "Check prior exposure")
    return {
        "seed": SEED, "runs": RUNS, "cases_per_run": CASES, "preset": PRESET,
        "trace": check_rules(), "prior_exposure_n_value": calibration,
        "input_sha256": {CONFIG.relative_to(ROOT).as_posix(): digest(CONFIG),
                         "scripts/uk_declaration_mapping.py": digest(Path(__file__))},
        "export": EXPORT, "export_sha256": digest(raw), "fields": fields,
        "observed": counts, "missing_for_endpoint": GAPS, "compatible": False,
        "decision": "Do not score the simulator. No matched calendar-enactment forecasts.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--simulate", action="store_true", help="rebuild validation campaign in temporary storage")
    parser.add_argument("--write", action="store_true", help="store the reviewed audit")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="uk-validation-") as folder:
        raw = run_campaign(Path(folder)) if args.simulate else ROOT / "reports" / EXPORT
        current = audit(raw)
    if args.write:
        OUT.parent.mkdir(exist_ok=True, parents=True)
        OUT.write_text(json.dumps(current, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    else:
        require(json.loads(OUT.read_text()) == current, "Validation evidence changed. Reassess mapping.")
    print(json.dumps(current["observed"], sort_keys=True))
    print(current["decision"])


if __name__ == "__main__":
    main()
