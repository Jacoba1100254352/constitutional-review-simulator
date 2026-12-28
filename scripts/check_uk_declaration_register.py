"""Check the dated UK register independently of the July 2026 analysis."""
import argparse
import csv
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urldefrag, urlsplit
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/uk-declaration-remedy"
CACHE = ROOT / "out/uk-declaration-remedy-sources"
ANCHOR_EVIDENCE = {
    "annex_initial_entry", "declaration_ruling", "declaration_reported", "judgment_date_only",
}
SCOPES = {"in_scope", "transitional", "uncommenced", "common_law", "already_amended"}
JUDICIAL = {
    "declaration_affirmed", "reversed", "reversal_affirmed", "reinstated",
    "appeal_review", "related_ruling", "declaration_on_appeal", "reasons_published",
}
LEGISLATIVE = {
    "prior_change", "framework_enacted", "framework_commenced", "remedy_enacted", "remedy_commenced",
    "partial_enacted", "partial_commenced", "related_enacted", "related_commenced",
}
EVENT_KINDS = JUDICIAL | LEGISLATIVE | {"policy_announced", "proposal_laid", "bill_introduced"}
SOURCE_KINDS = {"report_pdf", "document_pdf", "document_xml", "judgment_xml", "judgment_pdf", "instrument_xml", "locator"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_rows(name):
    with (DATA / name).open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source, strict=True))
    require(rows and all(None not in row and None not in row.values() for row in rows),
            f"Missing or ragged data in {name}")
    return rows


def unique(rows, key):
    result = {r[key]: r for r in rows}
    require(len(result) == len(rows) and "" not in result, f"Duplicate or empty {key}")
    return result


def check_source(url):
    location = urlsplit(url)
    require(location.scheme == "https" and location.hostname and not location.username
            and not location.password and not location.query, "Expected a public HTTPS source")


def check_inventories(snapshots, sources):
    editions = json.loads((DATA / "sources.json").read_text(encoding="utf-8"))["snapshots"]
    first_seen = {}
    require(len(snapshots) == sum(e["declaration_count"] for e in editions), "Extra edition")
    previous = {}
    for edition in editions:
        cutoff = edition["reporting_cutoff"]
        rows = unique([r for r in snapshots if r["reporting_cutoff"] == cutoff], "declaration_id")
        require(set(rows) == set(map(str, range(1, edition["declaration_count"] + 1))),
                f"Nonconsecutive IDs at {cutoff}")
        require(Counter(r["published_status"] for r in rows.values()) == edition["status_counts"],
                f"Published totals disagree at {cutoff}")
        source = sources["M" + cutoff[2:4]]
        require((source["url"], source["sha256"], source["source_date"]) ==
                (edition["pdf_url"], edition["sha256"], edition["publication_date"]), "Edition mismatch")
        if previous:
            require(sum(rows[k]["published_status"] != r["published_status"]
                        for k, r in previous.items()) == 11, "Incorrect revision count")
        for key in rows:
            first_seen.setdefault(key, date.fromisoformat(cutoff))
        previous = rows
    return first_seen


def check_records(anchors, events, sources, snapshots):
    for key, src in sources.items():
        check_source(src["url"])
        require(src["kind"] in SOURCE_KINDS and src["description"], f"Unsupported source {key}")
        if src["kind"] != "locator":
            require(re.fullmatch("[a-f0-9]{64}", src["sha256"]), f"Missing digest {key}")
        if src["source_date"]:
            date.fromisoformat(src["source_date"])
    by_url = unique(list(sources.values()), "url")
    first_seen = check_inventories(snapshots, sources)
    declarations = unique(anchors, "declaration_id")
    require(declarations.keys() == first_seen.keys(), "Incomplete declaration coverage")
    for key, row in declarations.items():
        anchor = date.fromisoformat(row["anchor_date"])
        for field in ("issuing_court", "issuing_reference", "case_label", "provision", "date_locator",
                      "order_locator", "support_source", "support_locator"):
            require(row[field].strip(), f"Missing {field} for {key}")
        require(row["scope"] in SCOPES and row["anchor_evidence"] in ANCHOR_EVIDENCE,
                f"Unknown scope or anchor type for {key}")
        require(anchor <= first_seen[key], f"Anchor postdates inventory {key}")
        if row["anchor_evidence"] == "judgment_date_only":
            require(anchor <= date.fromisoformat(row["date_upper_bound"]) <= first_seen[key],
                    f"Invalid proxy window for {key}")
        source = by_url[urldefrag(row["anchor_source_url"]).url]
        if source["kind"].startswith("judgment_"):
            require(source["source_date"] == row["anchor_date"], f"Ruling date mismatch {key}")
        if row["draft_anchor_date"] != row["anchor_date"]:
            require(row["coding_note"] and date.fromisoformat(row["draft_anchor_date"]) <= first_seen[key],
                    f"Unexplained anchor revision {key}")
        support = sources[row["support_source"]]
        require(support["kind"] == "report_pdf" and
                anchor <= date.fromisoformat(row["coverage_through"]) <= date.fromisoformat(support["source_date"]),
                f"Invalid observation period {key}")
        judgment = declarations[row["judgment_group_id"]]
        proceeding = declarations[row["proceeding_group_id"]]
        require(all(row[f] == judgment[f] for f in ("judgment_group_id", "proceeding_group_id",
                    "issuing_court", "issuing_reference", "anchor_date"))
                and proceeding["proceeding_group_id"] == row["proceeding_group_id"],
                f"Inconsistent court or proceeding group {key}")
    seen = {}
    for row in events:
        key, kind, inst = (row[x] for x in ("declaration_id", "event_kind", "instrument_id"))
        day = date.fromisoformat(row["event_date"])
        event = key, kind, inst or row["reference"]
        require(kind in EVENT_KINDS and event not in seen and row["reference"],
                f"Duplicate or incomplete event {event}")
        require((day < date.fromisoformat(declarations[key]["anchor_date"])) == (kind == "prior_change"),
                f"Event on wrong side of anchor {event}")
        require(bool(inst) == (kind in LEGISLATIVE), f"Instrument mismatch {event}")
        for field, url_field in (("date", "date_source_url"), ("link", "declaration_link_source_url")):
            src = sources[row[field + "_source"]]
            require(row[field + "_locator"] and urldefrag(row[url_field]).url == src["url"],
                    f"Unresolved {field} source or locator {event}")
        require((row["date_source"], row["date_locator"]) != (row["link_source"], row["link_locator"]),
                f"Date and legal link share one locator {event}")
        ds = sources[row["date_source"]]
        if ds["source_date"]:
            require(row["event_date"] <= ds["source_date"] or ds["kind"] == "instrument_xml",
                    f"Date outside supporting source {event}")
        if inst:
            require(inst in sources and sources[inst]["kind"] == "instrument_xml", f"Unknown instrument {event}")
            if not kind.endswith("_commenced"):
                require(inst == row["date_source"] and row["event_date"] == sources[inst]["source_date"],
                        f"Assent or making date mismatch {event}")
        seen[event] = day
    for (key, kind, ref), day in seen.items():
        if kind.endswith("_commenced"):
            start = key, kind.replace("commenced", "enacted"), ref
            require(start in seen and seen[start] <= day, f"Unmatched commencement {key} {ref}")
        if kind in ("reversal_affirmed", "reinstated", "declaration_on_appeal", "reasons_published"):
            require(any(i == key and k == "reversed" and t < day for (i, k, _), t in seen.items()),
                    f"No earlier reversal for {key}")
    for key, row in declarations.items():
        chain = row["required_instruments"].split()
        actual = {inst for i, k, inst in seen if i == key and k in ("remedy_enacted", "framework_enacted")}
        require(set(chain) == actual and len(chain) == len(actual), f"Incorrect enactment chain {key}")
        if row["scope"] == "already_amended":
            require(any(i == key and k == "prior_change" for i, k, _ in seen), f"Missing prior change {key}")
    return declarations


def source_path(src):
    require(re.fullmatch("[A-Za-z0-9-]+", src["source_id"]), "Unsafe source ID")
    if src["kind"] == "report_pdf":
        return CACHE / (src["source_date"][:4] + ".pdf")
    return CACHE / (src["source_id"] + "." + src["kind"].split("_")[-1])


def verify_bytes(src, raw, events):
    key = src["source_id"]
    require(hashlib.sha256(raw).hexdigest() == src["sha256"], f"Source digest mismatch {key}")
    if src["kind"].endswith("_pdf"):
        require(raw.startswith(b"%PDF"), f"Not a PDF {key}")
        return
    doc = ET.fromstring(raw)
    if src["kind"] == "document_xml":
        return
    if src["kind"] == "judgment_xml":
        stamp = doc.find(".//{*}FRBRdate")
        require(stamp is not None and stamp.get("name") == "judgment"
                and stamp.get("date") == src["source_date"], f"Judgment date mismatch {key}")
        return
    si = key.startswith("uksi-")
    node = doc.find(".//{*}" + ("Made" if si else "EnactmentDate"))
    require(node is not None and node.get("Date") == src["source_date"], f"Instrument date mismatch {key}")
    if si:
        made = date.fromisoformat(src["source_date"])
        formulas = {
            "uksi-2013-1198": made + timedelta(days=7), "uksi-2013-1200": made + timedelta(days=7),
            "uksi-2018-1413": made + timedelta(days=14),
            "uksi-2019-1458": max(date(2019, 12, 2), made + timedelta(days=1)),
        }
        for event in events:
            if event["instrument_id"] == key and event["event_kind"].endswith("_commenced"):
                dt = doc.find(".//{*}ComingIntoForce/{*}DateTime")
                commencement = dt.get("Date") if dt is not None else formulas[key].isoformat()
                require(commencement == event["event_date"], f"SI commencement mismatch {key}")


def verify_cache(sources, events, download):
    count = 0
    for src in sources.values():
        if not src["sha256"]:
            continue
        path = source_path(src)
        if download and not path.exists():
            with urlopen(src["url"], timeout=60) as response:
                raw = response.read()
            verify_bytes(src, raw, events)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as target:
                target.write(raw)
        else:
            require(path.is_file(), f"Missing private source {src['source_id']}. Use --fetch to acquire.")
            verify_bytes(src, path.read_bytes(), events)
        count += 1
    print(f"Verified {count} pinned sources. {len(sources)-count} locator-only references need manual reading.")


def load_register():
    events = read_rows("events.csv")
    sources = unique(read_rows("evidence-sources.csv"), "source_id")
    snapshots = read_rows("annex-a-statuses.csv")
    declarations = check_records(read_rows("declarations.csv"), events, sources, snapshots)
    return declarations, events, sources, snapshots


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-cache", action="store_true", help="also verify the private source copies")
    parser.add_argument("--fetch", action="store_true", help="acquire missing pinned copies and verify them")
    args = parser.parse_args()
    declarations, events, sources, _ = load_register()
    if args.verify_cache or args.fetch:
        verify_cache(sources, events, args.fetch)
    print(f"Checked {len(declarations)} declarations, {len(events)} events and {len(sources)} source records.")


if __name__ == "__main__":
    main()
