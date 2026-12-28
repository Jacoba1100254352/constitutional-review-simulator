"""Exploratory measurement checks. Read only the locked comparative evidence."""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
from collections import Counter, defaultdict
from itertools import groupby
from math import fsum, isclose, isfinite
from statistics import fmean

from generate_historical_tables import ROOT, STUDY, PROFILES, digest, load_evidence, number, table

OUT = ROOT / "reports/comparative-measurement"
COST = {"directCourtCost": .25, "upstreamScreeningCost": .20, "capacityStrainCost": .20,
        "institutionalDelayCost": .18, "implementationComplexity": .17}
# Output field, denominator. All but delay and costs have integer numerators.
RISK = {
    "emergencyReasonGivingRate": "emergencyOrders",
    "meritsFollowUpRate": "emergencyOrders",
    "legislativeResponseRate": "totalCases",
    "timelyLegislativeResponseRate": "replies",
    "averageLegislativeResponseDelay": "replies",
    "reversalRate": "reviewedCases",
    "meritsInvalidationRate": "meritsReviews",
    "invalidationLegislativeResponseRate": "meritsInvalidations",
    "intakeAcceptanceRate": "intakeFilings",
    "councilScreenRate": "reviewedCases",
    "complianceRate": "totalCases",
    "weakFormDeclarationRate": "totalCases",
    **dict.fromkeys([*COST, "totalInstitutionalCost", "shadowDocketAbuse"], "totalCases"),
}
CONTINUOUS = {*COST, "averageLegislativeResponseDelay", "totalInstitutionalCost", "shadowDocketAbuse"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def close(a, b):
    return isclose(a, b, rel_tol=1e-12, abs_tol=1e-12)


def count(x):
    require(isfinite(x) and x >= 0 and close(x, round(x)), "expected a nonnegative integer count")
    return round(x)


def summarize(values, exposures, continuous=False):
    """Zero-filled legacy mean, mean conditional on run support and count-weighted rate."""
    require(len(values) == len(exposures) > 0, "unpaired exposure data")
    eligible = []
    numerators = []
    for value, n in zip(values, exposures):
        n = count(n)
        require(0 <= value <= 1 and (n or value == 0), "invalid value or nonzero empty-run rate")
        if n:
            eligible.append(value)
            numerators.append(value * n if continuous else count(value * n))
    denominator = sum(exposures)
    numerator = fsum(numerators) if continuous else sum(numerators)
    return dict(runs=len(values), supported=len(eligible), zeroFilled=fmean(values),
                eligibleMean=fmean(eligible) if eligible else None,
                numerator=numerator, denominator=denominator,
                pooled=numerator / denominator if denominator else None)


def case_mix(first, forecasts, path):
    require(digest(path) == first["provenance"]["testSource"]["derivedSha256"], "changed SCDB derivative")
    with path.open(newline="", encoding="utf-8") as source:
        rows = [r for r in csv.DictReader(source) if int(r["term"]) == first["targetTerm"]]
    n = len(rows)
    require(len({r["caseId"] for r in rows}) == n == first["testN"], "duplicate or missing dispute")
    cats = forecasts["categories"]
    probabilities = {r["model"]: r["probabilities"] for r in forecasts["forecasts"]}
    observed = [cats.index(r["category"]) for r in rows]

    def brier(p, k):
        return fsum((x - (i == k)) ** 2 for i, x in enumerate(p))

    for row in first["modelScores"]:
        score = fmean(brier(probabilities[row["model"]], k) for k in observed)
        require(close(score, row["multiclass-brier"]), "Brier score mismatch")
    deltas = [brier(probabilities["recency-weighted-15y"], k) -
              brier(probabilities["frozen-generator"], k) for k in range(len(cats))]
    original = fmean(deltas[k] for k in observed)
    changes = [original + (deltas[j] - deltas[k]) / n
               for k in observed for j in range(len(cats)) if k != j]
    broad = {"1": "CRIMINAL_PROCEDURE", "2": "EQUALITY", "5": "EQUALITY", "3": "SPEECH",
             "10": "FEDERALISM", "11": "FEDERALISM", "8": "ADMINISTRATIVE_STATE"}
    alt = [cats.index(broad.get(r["issueArea"], "OTHER")) if r["mappingStatus"] == "explicit-issue"
           else k for r, k in zip(rows, observed)]
    return dict(n=n, labels=Counter(r["mappingStatus"] for r in rows),
                missingIssueOrArea=sum(not r["issue"] or not r["issueArea"] for r in rows),
                primary=original, oneRelabelMin=min(changes), oneRelabelMax=max(changes),
                areaOnly=fmean(deltas[k] for k in alt), changed=sum(a != b for a, b in zip(alt, observed)))


def sign_patterns(rows, cutoff):
    def sign(row):
        d = float(row["difference"])
        return 1 if d > cutoff else -1 if d < -cutoff else 0

    axes = {"context": 13, "profile": 4}
    result = {}
    for fixed, size in axes.items():
        groups = defaultdict(set)
        for row in rows:
            groups[row[fixed]].add(sign(row))
        require(len(groups) == size, "incomplete grid")
        result[fixed + "sWithClassChange"] = sum(len(s) > 1 for s in groups.values())
        result[fixed + "sWithOppositeSigns"] = sum({-1, 1} <= s for s in groups.values())
    return result


def audit_runs(path, protocol, tables):
    """One cell at a time, keyed by run number, never by row position."""
    scenarios = protocol["stressScenarioKeys"] + protocol["stressAblations"]
    n = protocol["simulationRuns"]
    denominators = {(r["profile"], r["context"], r["scenario"]): r
                    for r in tables["-conditional-denominators.csv"]}
    contrasts = defaultdict(list)
    for row in tables["-contrasts.csv"]:
        contrasts[row["profile"], row["context"]].append(row)
    results, paired, seen = [], [], set()
    with gzip.open(path, "rt", encoding="utf-8", newline="") as handle:
        for cell, rows in groupby(csv.DictReader(handle), lambda r: (r["profile"], r["context"])):
            require(cell not in seen and len(contrasts[cell]) == 71, "bad cell ordering or contrast set")
            seen.add(cell)
            runs = defaultdict(dict)
            for row in rows:
                arm, run = row["scenarioKey"], int(row["run"])
                require(arm in scenarios and 0 <= run < n and run not in runs[arm], "bad pairing")
                require(int(row["totalCases"]) == protocol["simulationCasesPerRun"], "changed case count")
                row["replies"] = count(int(row["totalCases"]) * float(row["legislativeResponseRate"]))
                require(int(row["invalidations"]) == int(row["meritsInvalidations"]), "invalidation mismatch")
                expected = sum(w * float(row[m]) for m, w in COST.items())
                require(close(expected, float(row["totalInstitutionalCost"])), "cost identity failed")
                for rate, num, den in (("reversalRate", "invalidations", "reviewedCases"),
                                       ("meritsInvalidationRate", "meritsInvalidations", "meritsReviews"),
                                       ("intakeAcceptanceRate", "reviewedCases", "intakeFilings")):
                    require(close(float(row[rate]) * int(row[den]), int(row[num])), rate + " mismatch")
                runs[arm][run] = row
            require(all(len(runs[arm]) == n for arm in scenarios), "missing run")
            for idx in range(n):
                for field in ("docketSha256", "objectsSha256", "averageTimeToReview"):
                    require(len({runs[a][idx][field] for a in scenarios}) == 1, "unequal " + field)
            for arm in scenarios:
                legacy = denominators[(*cell, arm)]
                for metric, risk in RISK.items():
                    x = [float(r[metric]) for r in runs[arm].values()]
                    w = [int(r[risk]) for r in runs[arm].values()]
                    stats = summarize(x, w, metric in CONTINUOUS)
                    if metric in ("emergencyReasonGivingRate", "meritsFollowUpRate", "timelyLegislativeResponseRate"):
                        a, b, c = {
                            "emergencyReasonGivingRate": ("ordersWithReasons", "emergencyOrders", "runsWithoutEmergencyOrders"),
                            "meritsFollowUpRate": ("meritsFollowUps", "emergencyOrders", "runsWithoutEmergencyOrders"),
                            "timelyLegislativeResponseRate": ("timelyResponses", "legislativeResponses", "runsWithoutLegislativeResponses")
                        }[metric]
                        require((stats["numerator"], stats["denominator"], stats["supported"]) ==
                                (int(legacy[a]), int(legacy[b]), n - int(legacy[c])), "pooled count mismatch")
                    results.append(dict(profile=cell[0], context=cell[1], scenario=arm, metric=metric,
                                        risk=risk, **stats))
            for r in contrasts[cell]:
                metric = r["metric"]
                left, right = runs[r["left"]], runs[r["right"]]
                differences = [float(left[i][metric]) - float(right[i][metric]) for i in range(n)]
                require(close(fmean(differences), float(r["difference"])), "paired contrast mismatch")
                if metric not in RISK or RISK[metric] == "totalCases":
                    continue
                risk = RISK[metric]
                common = [d for i, d in enumerate(differences) if int(left[i][risk]) and int(right[i][risk])]
                paired.append(dict(profile=cell[0], context=cell[1], contrast=r["contrast"], metric=metric,
                                   risk=risk, registered=r["difference"], lower=r["lower"], upper=r["upper"],
                                   bothSupported=len(common), commonRunMean=fmean(common) if common else None))
    require(len(seen) == len(contrasts) == 52 and len(denominators) == 416, "missing cells")
    return results, paired


def csv_output(rows):
    handle = io.StringIO(newline="")
    writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return handle.getvalue().encode()


def json_output(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def display_support(risk, paired):
    current, reasoned = "current-federal-court", "reasoned-emergency-review"
    rates = {(r["profile"], r["scenario"]): r for r in risk
             if r["context"] == "emergencyPressure-low" and r["metric"] == "emergencyReasonGivingRate"}
    rows = []
    for r in paired:
        if (r["contrast"], r["context"], r["metric"]) != (
                "emergency-base", "emergencyPressure-low", "emergencyReasonGivingRate"):
            continue
        profile = r["profile"]
        a, b = (rates[profile, arm] for arm in (reasoned, current))
        rows.append([PROFILES[profile], number(r["registered"]),
                     "[" + number(r["lower"]) + ", " + number(r["upper"]) + "]",
                     str(r["bothSupported"]), number(r["commonRunMean"]) if r["bothSupported"] else "NA",
                     str(a["numerator"]) + "/" + str(a["denominator"]),
                     str(b["numerator"]) + "/" + str(b["denominator"])])
    require(len(rows) == 4, "missing low-pressure contrast")
    return table("Reasons per emergency order at low emergency pressure.",
                 "tab:measurement-support", r"@{}lrrrrrr@{}",
                 ["Profile", r"$\Delta_0$", r"95\% interval", "Both", r"$\Delta_+$", "R", "C"], rows,
                 r"$\Delta_0$ is the registered reasoned minus current mean across 120 paired runs. "
                 r"The interval resamples these runs, retaining zeros for runs with no orders. "
                 r"The Both column counts runs with orders under both designs. $\Delta_+$ averages the difference "
                 r"over those runs. R and C show orders giving reasons over all orders, pooled separately for "
                 r"the reasoned and current designs. The last four columns are descriptive checks.").replace(
                     b"generate_historical_tables.py", b"audit_estimands.py")


def pooled_audit(rows, threshold):
    arms = defaultdict(dict)
    for r in rows:
        arms[r["scenario"]].setdefault(r["metric"], {})[(r["profile"], r["context"])] = r
    totals = {}
    for arm, records in arms.items():
        totals[arm] = {metric: [sum(r[k] for r in data.values()) for k in ("numerator", "denominator")]
                       for metric, data in records.items() if metric not in CONTINUOUS}
    signs = defaultdict(dict)
    for m in ("reversalRate", "meritsInvalidationRate"):
        l = arms["reasoned-emergency-review"][m]
        r = arms["current-federal-court"][m]
        for k in l:
            if l[k]["pooled"] is not None and r[k]["pooled"] is not None:
                signs[k][m] = l[k]["pooled"] - r[k]["pooled"]
    return dict(gridTotals=totals, invalidationSupport=[
        dict(profile=p, context=c, **d) for (p, c), d in signs.items()],
        materialOppositeInvalidationDirections=sum(len(v) == 2 and min(v.values()) < -threshold
                                                    and max(v.values()) > threshold for v in signs.values()),
        oppositeInvalidationDirections=sum(len(v) == 2 and min(v.values()) < 0 < max(v.values())
                                           for v in signs.values()))


def invalidation_figure(summary):
    """Label every bar with its rate and counts. Four bars share one zero and scale."""
    bars = [r"""% Auto-generated by paper/scripts/audit_estimands.py
\begin{figure}[htbp]
\centering
\small
\setlength{\tabcolsep}{4pt}
\begin{tabular}{@{}llrr@{}}
\toprule
Procedure & Invalidations (0 to 50\%) & Share & Events / eligible cases\\
\midrule"""]
    for title, metric in (("All reviewed cases", "reversalRate"),
                          ("Cases reaching the merits", "meritsInvalidationRate")):
        bars.append(r"\multicolumn{4}{@{}l}{\textit{" + title + r"}}\\[1pt]")
        for name, arm, shade in (("Current", "current-federal-court", "black!55"),
                                 ("Follow-up", "reasoned-emergency-review", "black!90")):
            n, d = summary["gridTotals"][arm][metric]
            require(0 < n < d / 2, "invalidation chart is out of scale")
            bars.append(name + rf" & \textcolor{{{shade}}}{{\rule{{{360*n/d:.3f}pt}}{{8pt}}}}"
                        + rf" & {100*n/d:.2f}\% & {n:,} / {d:,}" + r" \\")
        bars.append(r"\addlinespace[3pt]")
    bars.append(r"""\bottomrule
\end{tabular}
\caption{The same invalidations on two denominators. Bars start at zero and use the same scale. Counts pool simulated cases across 52 settings within each design. The same dockets recur across designs. I use OpenAI Codex to write the plotting code.}
\label{fig:invalidation}
\end{figure}""")
    return ("\n".join(bars) + "\n").encode("utf-8")


def build():
    first, forecasts, protocol, tables, inputs = load_evidence(ROOT)
    path = ROOT / "reports" / (STUDY + "-runs.csv.gz")
    path_data = ROOT / first["provenance"]["testSource"]["derivedPath"]
    manifest = ROOT / "reports" / (STUDY + "-manifest.json")
    require(digest(path) == json.loads(manifest.read_text())["outputSha256"]["-runs.csv.gz"],
            "unexpected run export")
    for src in (path, path_data, manifest, ROOT / "docs/comparative-measurement-addendum.md",
                ROOT / "paper/scripts/generate_historical_tables.py", ROOT / "paper/scripts/audit_estimands.py"):
        inputs[src.relative_to(ROOT).as_posix()] = digest(src)
    summary = case_mix(first, forecasts, path_data)
    risk, paired = audit_runs(path, protocol, tables)
    summary.update(pooled_audit(risk, protocol["practicalDifferenceThreshold"]))
    profiles = []
    for row in tables["-claim-matrix.csv"]:
        subset = [r for r in tables["-contrasts.csv"]
                  if r["contrast"] == row["contrast"] and r["metric"] == row["metric"]]
        require(len(subset) == 52, "incomplete component")
        profiles.append(dict(claim=row["claim"], metric=row["metric"],
                             **sign_patterns(subset, protocol["practicalDifferenceThreshold"])))
    switches = Counter((r["left"], r["right"]) for r in tables["-weight-grid-reversals.csv"]
                       if r["reversesAcrossGrid"] == "True")
    summary["preferenceReversals"] = {" / ".join(pair): switches[pair]
                                      for pair in sorted({(r["left"], r["right"])
                                                          for r in tables["-weight-grid-reversals.csv"]})}
    outputs = {"measurement_support.tex": display_support(risk, paired),
               "measurement_invalidation.tex": invalidation_figure(summary),
               "risk-sets.csv": csv_output(risk), "paired-support.csv": csv_output(paired),
               "grid.csv": csv_output(profiles), "checks.json": json_output(summary)}
    outputs["manifest.json"] = json_output(dict(
        purpose="Post-estimate diagnostics, December 2026. No model or forecast changes.",
        inputs=inputs, outputs={k: hashlib.sha256(v).hexdigest() for k, v in outputs.items()}))
    return outputs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    for name, content in build().items():
        target = (ROOT / "paper/tables" if name.endswith(".tex") else OUT) / name
        if args.write:
            OUT.mkdir(exist_ok=True)
            target.write_bytes(content)
        elif not target.exists() or target.read_bytes() != content:
            raise SystemExit("Stale measurement audit: " + name)
    print("Checked 49,920 design-runs, 3,692 paired differences and four docket scores.")
