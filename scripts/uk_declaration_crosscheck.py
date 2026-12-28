"""Optional comparison with the separately distributed Wallace (2026) workbook.

The licensed workbook is not an estimator input and is never copied here.
Use the July 2026 file from https://doi.org/10.5518/1931 under its terms.
"""
import argparse
import hashlib
import json
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

from check_uk_declaration_register import load_register, require
from uk_declaration_study import OUT, as_json, iso, outcome

EXPECTED = "1f7a2c81a91006731aa870ca07e0e831434e7a13545a156a696a8c6d80c408c5"
# Matched by proceeding after reading the names and citations. Workbook order,
# reversed, is chronological. The two widow-benefit decisions share a day.
LINK = [1, 2, 3, 5, 4, 6, 13, 14, 16, 7, 8, 9, 11, 12, 10, 17, 15,
        *range(18, 50), 54, 55, 58, 63, 64]
REVISITED = {"5", "10", "13", "14", "16", "17"}
RESULT = OUT / "reference-crosscheck.json"


def compare(path):
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == EXPECTED, "Unexpected workbook version")
    with zipfile.ZipFile(path) as archive:
        def dates(index):
            sheet = ET.fromstring(archive.read(f"xl/worksheets/sheet{index}.xml"))
            return [date(1899, 12, 30) + timedelta(days=int(c.findtext("{*}v")))
                    for c in sheet.iterfind(".//{*}c")
                    if c.get("r", "").rstrip("0123456789") == "B" and c.get("t", "n") == "n"
                    and c.findtext("{*}v")]

        references = {str(i): day for i, day in zip(LINK, reversed(dates(3)), strict=True)}
        n_timing = len(dates(7))
    rows, events, _, _ = load_register()
    histories = defaultdict(list)
    for e in events:
        histories[e["declaration_id"]].append(e)
    require(set(references) == {r["proceeding_group_id"] for r in rows.values()},
            "Crosswalk must cover exactly the independent proceeding labels")
    initial, current, changed = [], [], []
    for key, day in references.items():
        r = rows[key]
        if iso(r["draft_anchor_date"] if key in REVISITED else r["anchor_date"]) != day:
            initial.append(key)
        if iso(r["anchor_date"]) != day:
            current.append(key)
            # Only compare orders from that first judgment, not e.g. later appeals.
            for i, other in rows.items():
                if other["judgment_group_id"] == key:
                    result = outcome(other, histories[i])
                    alternate = outcome(other, histories[i], anchor=day)
                    if result.label != alternate.label:
                        changed.append(i)
    return {"reference": "Stuart Wallace (2026), https://doi.org/10.5518/1931", "sha256": EXPECTED,
            "matched_proceedings": len(references), "remedial_time_rows": n_timing,
            "different_first_dates_before_followup": sorted(initial, key=int),
            "different_first_dates_after_followup": sorted(current, key=int),
            "changed_binary_labels_if_remaining_dates_used": changed}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    result = compare(args.workbook)
    if args.write:
        RESULT.write_text(as_json(result))
    else:
        require(result == json.loads(RESULT.read_text()), "Comparison changed")
    print(as_json(result))
