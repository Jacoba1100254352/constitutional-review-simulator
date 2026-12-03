"""Reproduce the published status inventories in the two pinned Annex A PDFs."""

import argparse
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/uk-declaration-remedy"
CACHE = ROOT / "out/uk-declaration-remedy-sources"
HEADINGS = {
    "Overturned on appeal": "overturned",
    "Provisions already amended by primary legislation": "already_amended",
    "Addressed by Remedial Order": "remedial_order",
    "Addressed by other primary or secondary legislation": "other_legislation",
    "Addressed by various measures": "various_measures",
    "Open to appeal": "open_to_appeal",
    "Proposed to address by Remedial Order": "proposed_remedial_order",
    "Proposed to address by primary or secondary legislation": "proposed_other_legislation",
    "Under consideration": "under_consideration",
}
ENTRY = re.compile(r"^(\d+)(?:[\-–‒](\d+))?\.\s+\S")


def read_pdf(source):
    year = source["reporting_cutoff"][:4]
    cached = CACHE / f"{year}.pdf"
    if cached.exists():
        pdf = cached.read_bytes()
    else:
        with urlopen(source["pdf_url"], timeout=30) as response:
            pdf = response.read()
    if not pdf.startswith(b"%PDF-") or hashlib.sha256(pdf).hexdigest() != source["sha256"]:
        raise ValueError(f"{year} PDF differs from the pinned source")
    if not cached.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(pdf)
    return pdf


def extract_inventory(pdf, source):
    first, last = source["annex_pdf_pages"]
    text = subprocess.run(
        ["pdftotext", "-layout", "-f", str(first), "-l", str(last), "-", "-"],
        input=pdf, capture_output=True, check=True,
    ).stdout.decode("utf-8")
    pages = text.rstrip("\f").split("\f")
    if len(pages) != last - first + 1 or "Annex A: All declarations of" not in pages[0]:
        raise ValueError("Annex A pagination changed")

    entries = {}
    status = None
    for pdf_page, page in enumerate(pages, first):
        for line in map(str.strip, page.splitlines()):
            if line in HEADINGS:
                status = HEADINGS[line]
                continue
            match = ENTRY.match(line)
            if status is None or match is None:
                continue
            start = int(match[1])
            stop = int(match[2] or match[1])
            if not 1 <= start <= stop <= source["declaration_count"]:
                raise ValueError(f"invalid Annex A number range on PDF page {pdf_page}")
            for declaration in range(start, stop + 1):
                if declaration in entries:
                    raise ValueError(f"duplicate Annex A declaration {declaration}")
                entries[declaration] = (status, pdf_page)

    if set(entries) != set(range(1, source["declaration_count"] + 1)):
        raise ValueError("Annex A declaration numbers are incomplete")
    if Counter(status for status, _ in entries.values()) != source["status_counts"]:
        raise ValueError("Annex A entries do not reconcile to the published category totals")
    return entries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="regenerate the snapshot CSV")
    args = parser.parse_args()
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["reporting_cutoff", "declaration_id", "published_status", "pdf_page"])
    for source in json.loads((DATA / "sources.json").read_text())["snapshots"]:
        entries = extract_inventory(read_pdf(source), source)
        for declaration, (status, page) in sorted(entries.items()):
            writer.writerow([source["reporting_cutoff"], declaration, status, page])
        print(f"{source['reporting_cutoff']}: reconciled {len(entries)} declarations")
    destination = DATA / "annex-a-statuses.csv"
    result = output.getvalue().encode("utf-8")
    if args.write:
        destination.write_bytes(result)
    elif destination.read_bytes() != result:
        raise SystemExit("Annex A snapshot CSV differs from the pinned sources")


if __name__ == "__main__":
    main()
