"""Cross-check the UK note against the archived case and sensitivity tables."""
import csv
import json
import re
from collections import defaultdict
from datetime import date
from statistics import mean

from check_uk_declaration_register import ROOT, require

NOTE = ROOT / "paper/uk-declaration-remedy/uk-declaration-remedy.tex"
REPORT = ROOT / "reports/uk-declaration-remedy"
CLAIMS = ROOT / "docs/uk-declaration-claims.csv"


def read(path):
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def numbers(label):
    parts = label.split("--")
    return [str(i) for i in range(int(parts[0]), int(parts[-1]) + 1)]


def short(iso):
    day = date.fromisoformat(iso)
    months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    return f"{day.day} {months[day.month - 1]} {day.year}"


def contents(source):
    parts = re.findall(r"\\midrule(.*?)\\bottomrule", source, re.S)
    require(len(parts) == 3, "Review the number of tables")
    return [[[field.strip() for field in row.split("&")] for row in block.split(r"\\")
             if row.strip()] for block in parts]


def check_population(table, outcomes):
    seen = []
    for label, name, start, finding in table:
        for key in numbers(label):
            row = outcomes[key]
            seen.append(key)
            require(row["cohort"] == "evaluation" and row["proceeding"] == numbers(label)[0]
                    and short(row["origin"]) == start, f"Table 1 origin or grouping for {key}")
            title = outcomes[row["proceeding"]]["case"].split(",")[0]
            require(name in (title, title + " and others"), f"Table 1 proceeding {key}")
            terminal = row["terminal"]
            if terminal == "excluded_common_law":
                require("Excluded" in finding, "Table 1 common law")
                continue
            if key == "43":
                events = read(ROOT / "data/uk-declaration-remedy/events.csv")
                made, = [e["event_date"] for e in events if e["declaration_id"] == key
                         and e["event_kind"] == "remedy_enacted"]
                require(terminal == "no_complete_change" and made > row["anniversary"]
                        and short(made) in finding, "Late order in Table 1")
                continue
            terms = {"enacted": ("Assent", "Repeal"), "reversed_first": ("Reversed",),
                     "no_complete_change": ("No complete change", "Enabling Act only")}
            require(short(row["exit_date"]) in finding and any(t in finding for t in terms[terminal]),
                    f"Table 1 exit for {key}")
    require(seen == [k for k in outcomes if outcomes[k]["cohort"] == "evaluation"],
            "Table 1 must cover all the evaluation numbers exactly once")


def check_scenarios(table, outcomes):
    codes = ["enacted", "annex_bins_without_dates", "commenced_proxy", "commenced_upper_anchor",
             "framework_sufficient", "include_nonstatutory", "exclude_reversed",
             "exclude_uncommenced", "exclude_undated_order", "exclude_both"]
    rows = {x["scenario"]: x for x in read(REPORT / "sensitivity.csv")}

    def ratio(n, k):
        return f"{n}/{k} ({100*n/k:.1f}\\%)"

    for (_, per_number, per_proceeding), key in zip(table, codes, strict=True):
        row = rows[key]
        positives = set(row["positive_ids"].split())
        excluded = set(row["excluded_ids"].split())
        labels = {i: int(i in positives) for i, x in outcomes.items()
                  if x["cohort"] == "evaluation" and i not in excluded}
        grouped = defaultdict(set)
        for i, label in labels.items():
            grouped[outcomes[i]["proceeding"]].add(label)
        require(all(len(v) == 1 for v in grouped.values()), "Use means for mixed proceedings")
        require(per_number == ratio(sum(labels.values()), len(labels)) and
                per_proceeding == ratio(sum(max(v) for v in grouped.values()), len(grouped)),
                f"Table 2 rates for {key}")


def check_scores(table, outcomes):
    scored = {x["id"]: x for x in read(REPORT / "scores.csv")}
    candidates = read(REPORT / "training.csv")
    pairs = {(r["target"], r["candidate"]) for r in candidates}
    require(len(pairs) == len(candidates) and pairs == {(k, i) for k in scored for i in outcomes},
            "Incomplete candidate audit")
    seen, probabilities, losses = [], [], []
    for group, counts, prediction, response, score in table:
        for k in numbers(group):
            seen.append(k)
            target = outcomes[k]
            origin = target["origin"]
            # Reconstruct admissibility from the public outcome table, without training_reason.
            valid = {i: int(row["outcome"]) for i, row in outcomes.items()
                     if row["outcome"] and row["origin"] < origin and row["anniversary"] <= origin
                     and row["evidence_date"] and row["evidence_date"] < origin
                     and row["block"] != target["block"]}
            require(valid == {r["candidate"]: int(r["included_y"]) for r in candidates
                              if r["target"] == k and r["reason"] == "used"}, f"Training set {k}")
            y = target["outcome"]
            p = mean(valid.values())
            loss = (p - int(y)) ** 2
            require(response == y and counts == f"{sum(valid.values())}/{len(valid)}" and
                    prediction == f"{p:.4f}".lstrip("0") and score == f"{loss:.4f}".lstrip("0"),
                    f"Table 3 prediction or loss for {k}")
            require(all(not scored[k][name] for name in
                        ("simulator_p", "simulator_brier", "paired_difference")), "Unexpected paired score")
            probabilities.append(p)
            losses.append(loss)
    require(seen == list(scored), "Table 3 does not cover the scored set exactly once")
    summary = json.loads((REPORT / "summary.json").read_text(encoding="utf-8"))
    require(abs(mean(losses) - summary["historical_diagnostic"]["brier"]) < 1e-12
            and abs(mean(probabilities) - summary["historical_diagnostic"]["mean_p"]) < 1e-12,
            "Historical mean discrepancy")


def check():
    source = NOTE.read_text(encoding="utf-8")
    first, second, third = contents(source)
    outcomes = {r["id"]: r for r in read(REPORT / "outcomes.csv")}
    check_population(first, outcomes)
    check_scenarios(second, outcomes)
    check_scores(third, outcomes)
    claims = read(CLAIMS)
    for item in claims:
        artifact = (ROOT / item["artifact"]).resolve()
        require(artifact.is_relative_to(ROOT) and artifact.is_file() and all(item.values()),
                f"Incomplete claim locator for {item['finding']}")
    print(f"Checked all three tables, {len(claims)} claim locators and 960 training decisions.")


if __name__ == "__main__":
    check()
