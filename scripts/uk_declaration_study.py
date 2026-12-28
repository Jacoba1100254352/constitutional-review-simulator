"""Retrospective UK event histories and historical-rate diagnostics, standard library only."""
import argparse
import csv
import hashlib
import io
import json
import random
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import product
from math import fsum
from statistics import mean
from pathlib import Path

from check_uk_declaration_register import DATA, ROOT, load_register, require

FIRST = date(2019, 8, 1)
LAST = date(2024, 7, 31)
CUTOFF = date(2026, 7, 31)
ELIGIBLE = {"in_scope", "transitional", "uncommenced"}
OUT = ROOT / "reports/uk-declaration-remedy"
SEED = 20261228
DRAWS = 20000
iso = date.fromisoformat


def anniversary(start):
    try:
        return start.replace(year=start.year + 2)
    except ValueError:
        return date(start.year + 2, 2, 28)


def cohort(start):
    if start < FIRST:
        return "reference"
    return "evaluation" if start <= LAST else "later"


def select(events, kind):
    return [iso(e["event_date"]) for e in events if e["event_kind"] == kind]


@dataclass(frozen=True)
class Outcome:
    status: str
    label: int | None
    day: date | None


def outcome(row, events, cutoff=CUTOFF, *, endpoint="enacted", anchor=None, eligible=ELIGIBLE):
    """Only events observable within this window may determine its first exit."""
    require(endpoint in ("enacted", "commenced"), "Invalid endpoint")
    start = anchor or iso(row["anchor_date"])
    if row["scope"] not in eligible:
        return Outcome("excluded_" + row["scope"], None, None)
    if start > cutoff:
        return Outcome("not_yet_entered", None, None)
    limit = min(anniversary(start), cutoff)
    window = [e for e in events if start <= iso(e["event_date"]) <= limit]
    reversal = min(select(window, "reversed"), default=None)
    required = set(row["required_instruments"].split())
    dates = {e["instrument_id"]: iso(e["event_date"]) for e in window
             if e["event_kind"] in {"framework_" + endpoint, "remedy_" + endpoint}}
    # A framework still lacks the remedial action even if a later instrument is unknown.
    final = select(window, "remedy_" + endpoint)
    complete = max(dates[k] for k in required) if required and required <= dates.keys() and final else None
    # A record of only one necessary Act with affirmative coverage and
    # no second Act is an observed incomplete chain. If the coverage itself
    # is missing, no later instrument may fill that evidentiary gap.
    if final and not required:
        return Outcome("missing_chain", None, None)
    if complete and complete == reversal:
        return Outcome("unresolved_priority", None, None)
    if reversal and (not complete or reversal < complete):
        return Outcome("reversed_first", 0, reversal)
    if complete:
        return Outcome(endpoint, 1, complete)
    if not row.get("coverage_through") or iso(row["coverage_through"]) < limit:
        return Outcome("missing_coverage", None, None)
    if limit < anniversary(start):
        return Outcome("censored", None, limit)
    return Outcome("no_complete_change", 0, limit)


def evidence_day(row, events, sources):
    """Conservative latest dated support for the 24-month binary label.

    The register's annual support record covers the case and its disposition.
    Later historical narratives and confirmations cannot backfill a forecast.
    """
    result = outcome(row, events)
    if result.label is None:
        return None
    supported = [iso(sources[row["support_source"]]["source_date"])]
    kinds = {"framework_enacted", "remedy_enacted"} if result.label else {"reversed"}
    for event in events:
        if event["event_kind"] in kinds and iso(event["event_date"]) <= result.day:
            for key in ("date_source", "link_source"):
                stamp = sources[event[key]]["source_date"]
                if stamp:
                    supported.append(iso(stamp))
    return max(supported)


def groups(rows, histories):
    """Connected components over proceedings and common instruments, before eligibility."""
    owners = {}
    component = {k: k for k in rows}
    for k, r in rows.items():
        keys = {("proceeding", r["proceeding_group_id"])}
        keys |= {("instrument", e["instrument_id"]) for e in histories[k]
                 if e["instrument_id"] and iso(e["event_date"]) <= CUTOFF}
        for identity in sorted(keys):
            other = owners.setdefault(identity, k)
            joined = {component[other], component[k]}
            if len(joined) > 1:
                first = min(joined, key=int)
                component = {i: first if block in joined else block for i, block in component.items()}
    return component


def training_reason(origin, candidate, label, available, connected):
    if iso(candidate["anchor_date"]) >= origin:
        return "not_earlier"
    if connected:
        return "related"
    if candidate["scope"] not in ELIGIBLE:
        return "ineligible"
    if anniversary(iso(candidate["anchor_date"])) > origin:
        return "immature"
    if label is None:
        return "missing"
    if not available or available >= origin:
        return "not_documented_before_origin"
    return "used"


def training(k, rows, outcomes, availability, blocks, origin=None):
    start = origin or iso(rows[k]["anchor_date"])
    return {i: training_reason(start, r, outcomes[i].label, availability[i], blocks[i] == blocks[k])
            for i, r in rows.items()}


def loss(p, label):
    require(0 <= p <= 1 and label in (0, 1), "Invalid probability or label")
    return (p - label) ** 2


def cluster_mean(values, block):
    grouped = defaultdict(list)
    for k, v in values.items():
        grouped[block[k]].append(v)
    return mean(mean(g) for g in grouped.values())


def resample(values, block, seed=SEED, draws=DRAWS):
    """Resample whole connected components, retaining the declaration-weighted estimand."""
    grouped = defaultdict(list)
    for k, v in values.items():
        grouped[block[k]].append(v)
    if len(grouped) < 2:
        return None
    rng = random.Random(seed)
    totals = [(fsum(grouped[g]), len(grouped[g])) for g in sorted(grouped, key=int)]
    samples = []
    for _ in range(draws):
        sample = rng.choices(totals, k=len(totals))
        samples.append(fsum(t[0] for t in sample) / sum(t[1] for t in sample))
    samples.sort()
    return [samples[int((draws - 1) * p)] for p in (0.025, 0.975)]


def paired(labels, baseline, simulation, blocks):
    """For a future compatible prediction file only. Positive favors the historical rate."""
    diffs = {k: loss(simulation[k], y) - loss(baseline[k], y) for k, y in labels.items()
             if y is not None and k in baseline and k in simulation}
    return {"n": len(diffs), "missing_ids": [k for k in labels if k not in diffs],
            "case_differences": diffs,
            "brier_difference": mean(diffs.values()) if diffs else None,
            "interval": resample(diffs, blocks)}


def summarize(values, proceeding):
    known = {k: v for k, v in values.items() if v is not None}
    return {"successes": sum(known.values()), "n": len(known),
            "unassessed": len(values) - len(known),
            "proceedings": len({proceeding[i] for i in known}),
            "rate": mean(known.values()) if known else None,
            "equal_proceeding": cluster_mean(known, proceeding) if known else None}


def sharp_rates(values, proceeding):
    """Bounds for a fixed eligible population with any binary labels unavailable."""
    require(values and all(v in (0, 1, None) for v in values.values()), "Need a binary population")
    filled = [{i: (replacement if y is None else y) for i, y in values.items()}
              for replacement in (0, 1)]
    return [(mean(v.values()), cluster_mean(v, proceeding)) for v in filled]


def anchor_bounds(rows, histories, targets, procedures, outcomes, availability, blocks):
    """Enumerate days, not subjective probabilities, for the one unlocated order."""
    unknown = [k for k in targets if rows[k]["date_upper_bound"]]
    require(unknown == ["58"], "Review the uncertain order set before computing joint bounds")
    key = unknown[0]
    r = rows[key]
    first, last = iso(r["anchor_date"]), iso(r["date_upper_bound"])
    require(FIRST <= first <= last <= LAST, "Anchor range crosses the evaluation boundary")
    days = [first + timedelta(days=d) for d in range((last - first).days + 1)]
    stable = [k for k in targets if k != key]
    base = {endpoint: {k: outcome(rows[k], histories[k], endpoint=endpoint).label for k in stable}
            for endpoint in ("enacted", "commenced")}
    support = []
    for day in days:
        reasons = training(key, rows, outcomes, availability, blocks, origin=day)
        used = [outcomes[i].label for i, reason in reasons.items() if reason == "used"]
        answers = {endpoint: outcome(r, histories[key], endpoint=endpoint, anchor=day).label
                   for endpoint in base}
        support.append(dict(id=key, anchor=day, anniversary=anniversary(day), **answers,
                            train_y=sum(used), train_n=len(used), baseline=mean(used) if used else None))
    bounds = []
    for endpoint, others in base.items():
        for law in ("all", "operating"):
            fixed = {k: v for k, v in others.items() if law == "all" or rows[k]["scope"] != "uncommenced"}
            for enrollment in ("reported_window", "order_may_be_later"):
                variants = [dict(fixed, **{key: s[endpoint]}) for s in support]
                if enrollment == "order_may_be_later":
                    variants.append(fixed)
                ranges = [rates for v in variants for rates in sharp_rates(v, procedures)]
                bounds.append(dict(endpoint=endpoint, law=law, enrollment=enrollment,
                                   min_n=min(map(len, variants)), max_n=max(map(len, variants)),
                                   low=min(q[0] for q in ranges), high=max(q[0] for q in ranges),
                                   equal_proceeding_low=min(q[1] for q in ranges),
                                   equal_proceeding_high=max(q[1] for q in ranges)))
    return support, bounds


def leave_out(labels, procedures, blocks, errors, training_sets, outcomes):
    """Remove a proceeding and its linked component also from historical training."""
    for group in sorted({procedures[k] for k in labels}, key=int):
        removed = [k for k in labels if procedures[k] == group]
        retained = {k: v for k, v in labels.items() if k not in removed}
        held_blocks = {blocks[k] for k in removed}
        reduced, dropped = {}, set()
        for k, y in retained.items():
            used = [i for i in training_sets[k] if blocks[i] not in held_blocks]
            dropped.update(set(training_sets[k]).difference(used))
            if used:
                reduced[k] = loss(mean(outcomes[i].label for i in used), y)
        common = [k for k in reduced if k in errors]
        yield dict(omitted=group, removed=" ".join(removed), **summarize(retained, procedures),
                   historical_scored=len(common),
                   historical_fixed=mean(errors[k] for k in common) if common else None,
                   dropped_from_training=" ".join(sorted(dropped, key=int)),
                   historical_refit=mean(reduced[k] for k in common) if common else None)


def fmt(x):
    if x is None:
        return ""
    if isinstance(x, float):
        return f"{x:.9f}"
    return str(x)


def as_csv(records):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(records[0]), lineterminator="\n")
    writer.writeheader()
    for row in records:
        writer.writerow({k: fmt(v) for k, v in row.items()})
    return stream.getvalue()


def as_json(data):
    return json.dumps(data, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n"


def sha256(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def reference_alternatives(histories, rows, outcomes, labels, training_sets):
    """Post-estimate interpretation checks, holding forecast occasions fixed."""
    draft = {i: outcome(rows[i], histories[i], anchor=iso(rows[i]["draft_anchor_date"])).label
             for i in rows if cohort(iso(rows[i]["anchor_date"])) == "reference" and rows[i]["scope"] in ELIGIBLE}
    require(None not in draft.values(), "Review unavailable comparison at draft anchors")
    require(all(anniversary(iso(rows[i]["draft_anchor_date"])) < FIRST for i in draft
                if rows[i]["draft_anchor_date"] != rows[i]["anchor_date"]),
            "Draft revision touches a forecast origin")

    def alternative(name, changes):
        ps, affected = {}, set()
        for k, used in training_sets.items():
            if k not in labels:
                continue
            revised = {i: changes.get(i, outcomes[i].label) for i in used}
            affected.update(i for i, val in revised.items() if outcomes[i].label != val)
            numeric = [x for x in revised.values() if x is not None]
            if numeric:
                ps[k] = mean(numeric)
        return dict(scenario=name, changed_training_ids=" ".join(sorted(affected, key=int)), n=len(ps),
                    mean_p=mean(ps.values()) if ps else None,
                    brier=mean(loss(p, labels[k]) for k, p in ps.items()) if ps else None)

    single = [alternative(name, assignment) for name, assignment in (
        ("primary", {}), ("draft_reference_anchors", draft), ("exclude_16", {"16": None}),
        ("exclude_22", {"22": None}), ("exclude_22_25", {"22": None, "25": None}),
        ("exclude_28", {"28": None}), ("28_no_cure", {"28": 0}),
        ("exclude_22_25_28", {"22": None, "25": None, "28": None}),
        ("exclude_36", {"36": None}), ("exclude_unreported_court_9", {"9": None}),
    )]
    # These are explicit stress choices, not draws from a probability model.
    choices = {"9": (1, None), "16": (0, 1, None), "22": (1, None),
               "25": (0, None), "28": (1, 0, None), "36": (0, None)}
    joint = []
    for values in product(*choices.values()):
        assignment = dict(zip(choices, values))
        codes = {f"id{k}": "omit" if v is None else v for k, v in assignment.items()}
        joint.append({**codes, **alternative("joint", assignment)})
    return single, joint


def compare_inventories(rows, inventories, procedures, labels):
    before = {i: inventories["2025", i] for i in rows if ("2025", i) in inventories}
    revised = {i: inventories["2026", i] for i in rows}
    changed = [k for k in before if before[k] != revised[k]]
    bins = {k: int(revised[k] in {"other_legislation", "remedial_order"}) for k in labels}
    stats = dict(changed_ids=changed, by_proceeding=dict(Counter(procedures[k] for k in changed)),
                 new_ids=[i for i in rows if i not in before],
                 timed_only=[i for i in labels if labels[i] and not bins[i]],
                 bin_only=[i for i in labels if bins[i] and not labels[i]],
                 both=[i for i in labels if labels[i] and bins[i]])
    return bins, stats


def compute():
    rows, events, sources, snapshots = load_register()
    histories = defaultdict(list)
    for event in events:
        histories[event["declaration_id"]].append(event)
    procedures = {k: r["proceeding_group_id"] for k, r in rows.items()}
    blocks = groups(rows, histories)
    outcomes = {k: outcome(r, histories[k]) for k, r in rows.items()}
    effective = {k: outcome(r, histories[k], endpoint="commenced") for k, r in rows.items()}
    available = {k: evidence_day(r, histories[k], sources) for k, r in rows.items()}
    phase = {k: cohort(iso(r["anchor_date"])) for k, r in rows.items()}
    inventories = {(s["reporting_cutoff"][:4], s["declaration_id"]): s["published_status"]
                   for s in snapshots}
    published = {k: inventories["2026", k] for k in rows}
    enrolled = [k for k in rows if phase[k] == "evaluation"]
    targets = [k for k in enrolled if rows[k]["scope"] in ELIGIBLE]
    labels = {k: outcomes[k].label for k in targets if outcomes[k].label is not None}
    bins, changes = compare_inventories(rows, inventories, procedures, labels)
    register = []
    for k, r in rows.items():
        start = iso(r["anchor_date"])
        last = iso(r["date_upper_bound"]) if r["date_upper_bound"] else start
        end = outcome(r, histories[k], endpoint="commenced", anchor=last)
        result = outcomes[k]
        register.append(dict(id=k, case=r["case_label"], cohort=phase[k], proceeding=procedures[k],
                        block=blocks[k], scope=r["scope"], origin=start, anniversary=anniversary(start),
                        coverage=r["coverage_through"], terminal=result.status, exit_date=result.day,
                        outcome=result.label, evidence_date=available[k], commencement=effective[k].status,
                        commencement_y=effective[k].label, latest_anchor_commencement_y=end.label,
                        published_2025=inventories.get(("2025", k)), published_2026=published[k],
                        post_cutoff_events=sum(iso(e["event_date"]) > CUTOFF for e in histories[k])))
    scores, audit, forecasts, errors, training_sets = [], [], {}, {}, {}
    for k in targets:
        reasons = training(k, rows, outcomes, available, blocks)
        used = {i: outcomes[i].label for i, code in reasons.items() if code == "used"}
        training_sets[k] = list(used)
        for i, code in reasons.items():
            audit.append(dict(target=k, origin=rows[k]["anchor_date"], candidate=i,
                              reason=code, mature_on=anniversary(iso(rows[i]["anchor_date"])),
                              evidence_date=available[i], included_y=used.get(i)))
        if used:
            forecasts[k] = mean(used.values())
            if k in labels:
                errors[k] = loss(forecasts[k], labels[k])
        scores.append(dict(id=k, proceeding=procedures[k], block=blocks[k], origin=rows[k]["anchor_date"],
                           training_successes=sum(used.values()), training_n=len(used),
                           latest_evidence=max((available[i] for i in used), default=None),
                           training_ids=" ".join(used), outcome=labels.get(k), historical_p=forecasts.get(k),
                           historical_brier=errors.get(k), simulator_p=None, simulator_brier=None,
                           paired_difference=None, reason="no compatible observation model"))
    # Test a deliberately naive reading of administrative bins only after fitting the benchmark.
    sensitivity = []
    def scenario(name, values):
        sensitivity.append({"scenario": name, **summarize(values, procedures),
                            "positive_ids": " ".join(k for k, v in values.items() if v),
                            "excluded_ids": " ".join(k for k in enrolled if k not in values)})
    scenario("enacted", {k: outcomes[k].label for k in targets})
    scenario("include_nonstatutory", {i: outcome(rows[i], histories[i], eligible=ELIGIBLE | {"common_law"}).label
                                       for i in enrolled})
    scenario("exclude_uncommenced", {i: y for i, y in labels.items() if rows[i]["scope"] != "uncommenced"})
    scenario("exclude_undated_order", {i: y for i, y in labels.items() if not rows[i]["date_upper_bound"]})
    scenario("exclude_both", {i: y for i, y in labels.items() if not rows[i]["date_upper_bound"]
                              and rows[i]["scope"] != "uncommenced"})
    scenario("omit_five_dillon", {i: y for i, y in labels.items() if procedures[i] != "49"})
    scenario("exclude_reversed", {i: y for i, y in labels.items() if outcomes[i].status != "reversed_first"})
    scenario("commenced_proxy", {k: effective[k].label for k in labels})
    scenario("commenced_upper_anchor", {k: outcome(rows[k], histories[k], endpoint="commenced",
             anchor=iso(rows[k]["date_upper_bound"] or rows[k]["anchor_date"])).label for k in labels})
    scenario("original_draft_anchors", {k: outcome(rows[k], histories[k],
             anchor=iso(rows[k]["draft_anchor_date"])).label for k in labels})
    scenario("framework_sufficient", {k: int(y or any(t <= anniversary(iso(rows[k]["anchor_date"]))
             for t in select(histories[k], "framework_enacted"))) for k, y in labels.items()})
    scenario("annex_bins_without_dates", bins)
    support, bounds = anchor_bounds(rows, histories, targets, procedures, outcomes, available, blocks)
    omissions = list(leave_out(labels, procedures, blocks, errors, training_sets, outcomes))
    train_sensitivity, joint = reference_alternatives(histories, rows, outcomes, labels, training_sets)
    # Deliberately empty until there is a validated simulated endpoint. No proxy scoring.
    comparison = paired({k: outcomes[k].label for k in targets}, forecasts, {}, blocks)
    summary = {
        "design": "retrospective", "cutoff": str(CUTOFF), "window": [str(FIRST), str(LAST)],
        "inventory": {"rows": len(rows), "events": len(events), "by_cohort": dict(Counter(phase.values())),
                      "after_cutoff": [[e["declaration_id"], e["event_date"]] for e in events
                                       if iso(e["event_date"]) > CUTOFF]},
        "inventory_comparison": changes,
        "reference": dict(Counter(outcomes[k].status for k in rows if phase[k] == "reference")),
        "reference_sensitivity": {
            "combinations": len(joint),
            "mean_p": [fn(row["mean_p"] for row in joint) for fn in (min, max)],
            "brier": [fn(row["brier"] for row in joint) for fn in (min, max)],
        },
        "enrolled": {"declarations": len(enrolled), "proceedings": len({procedures[i] for i in enrolled}),
                     "excluded": {i: outcomes[i].status for i in enrolled if i not in targets}},
        "primary": {**summarize({k: outcomes[k].label for k in targets}, procedures), "counts": dict(Counter(outcomes[k].status for k in targets)),
                    "missing_ids": [k for k in targets if k not in labels],
                    "enactment_ids": [k for k in labels if labels[k]], "interval": resample(labels, blocks),
                    "blocks": len({blocks[k] for k in labels}), "annex_overturned":
                    [k for k in labels if published[k] == "overturned"]},
        "later": dict(Counter(outcomes[k].status for k in rows if phase[k] == "later")),
        "historical_diagnostic": {"n": len(errors), "mean_p": mean(forecasts[k] for k in errors),
                                  "observed": mean(labels[k] for k in errors),
                                  "brier": mean(errors.values()), "interval": resample(errors, blocks),
                                  "equal_proceeding_brier": cluster_mean(errors, procedures)},
        "paired_comparison": comparison,
        "bootstrap": {"seed": SEED, "draws": DRAWS, "unit": "connected component, fixed forecasts",
                      "quantiles": "sorted zero-based floor((draws-1)*p), p=0.025 and 0.975"},
    }
    return {"outcomes.csv": as_csv(register), "scores.csv": as_csv(scores),
            "anchor-sensitivity.csv": as_csv(support), "bounds.csv": as_csv(bounds),
            "training.csv": as_csv(audit), "sensitivity.csv": as_csv(sensitivity),
            "leave-one-out.csv": as_csv(omissions), "training-sensitivity.csv": as_csv(train_sensitivity),
            "training-joint.csv": as_csv(joint), "summary.json": as_json(summary)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="regenerate checked outputs")
    args = parser.parse_args()
    results = compute()
    files = sorted([*DATA.glob("*.csv"), DATA / "sources.json", DATA / "adjudication.md", Path(__file__).resolve(),
                    ROOT / "scripts/check_uk_declaration_register.py",
                    ROOT / "docs/uk-declaration-remedy-protocol.md"])
    results["manifest.json"] = as_json({
        "inputs": {p.relative_to(ROOT).as_posix(): sha256(p) for p in files},
        "outputs": {name: hashlib.sha256(body.encode()).hexdigest() for name, body in results.items()},
    })
    if args.write:
        OUT.mkdir(parents=True, exist_ok=True)
    for name, body in results.items():
        path = OUT / name
        if args.write:
            path.write_bytes(body.encode())
        else:
            require(path.is_file() and path.read_bytes() == body.encode(), f"Stale analysis {name}")
    print(f"{'Wrote' if args.write else 'Verified'} {len(results)} UK study artifacts.")


if __name__ == "__main__":
    main()
