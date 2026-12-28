#!/usr/bin/env python3
"""Assemble and validate anonymous JLC review and replication bundles."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import shutil
import subprocess
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PAPER_DIR = ROOT / "paper"
SUBMISSION_DIR = ROOT / "submission"
MANUSCRIPT_TEX_NAME = "constitutional-review-design-stress-test.tex"
MANUSCRIPT_PDF_NAME = "constitutional-review-design-stress-test.pdf"
MANUSCRIPT_PDF = PAPER_DIR / "build" / MANUSCRIPT_PDF_NAME
SUPPLEMENT_PDF = PAPER_DIR / "build" / "supplementary-appendix.pdf"


REPLICATION_PREFIXES = [
    "Makefile",
    "README.md",
    "config",
    "data",
    "docs",
    "paper",
    "reports",
    "scripts",
    "src",
]

EXCLUDED_SUFFIXES = {
    ".aux",
    ".class",
    ".fdb_latexmk",
    ".fls",
    ".iml",
    ".log",
    ".out",
    ".pdf",
    ".pyc",
    ".synctex.gz",
}

EXCLUDED_PARTS = {
    ".git",
    ".idea",
    "build",
    "out",
    "submission",
    "__pycache__",
    "source-cache",
}

EXCLUDED_NAMES = {
    ".DS_Store",
}

REVIEW_REPLICATION_EXCLUDED_REPORT_SUFFIXES = {
    "-cases.csv.gz",
    "-objects.csv.gz",
    "-dockets.csv.gz",
    "-segments.csv.gz",
    "-intervals.csv",
    "-period-intervals.csv",
    "-doctrine-intervals.csv",
    "-pipeline-intervals.csv",
    "-policy-domain-intervals.csv",
    "-composition-intervals.csv",
    "-calibration-intervals.csv",
}


def ensure_inputs() -> None:
    missing = [path for path in [MANUSCRIPT_PDF, SUPPLEMENT_PDF] if not path.exists()]
    if missing:
        joined = ", ".join(str(path.relative_to(ROOT)) for path in missing)
        raise SystemExit(f"missing build artifact(s): {joined}; run make paper-pdf-check first")


def run(command: list[str], *, cwd: Path = ROOT) -> None:
    subprocess.run(command, cwd=cwd, check=True)


def refresh_pdfs() -> None:
    run(["python3", "scripts/check_research_data_quality.py"])
    run(["python3", "scripts/build_court_profiles.py", "--write"])
    run(["python3", "scripts/build_empirical_platform_report.py", "--write"])
    run(["python3", "paper/scripts/generate_figures.py"])
    run(["python3", "paper/scripts/generate_tables.py"])
    run(["python3", "paper/scripts/generate_supplement.py"])
    run(["python3", "paper/scripts/generate_historical_tables.py"])
    run(["python3", "-B", "paper/scripts/audit_estimands.py"])
    run(["python3", "paper/scripts/check_jlc_format.py"])
    run(
        ["latexmk", "-pdf", "-interaction=nonstopmode", "-halt-on-error", "-outdir=build", MANUSCRIPT_TEX_NAME],
        cwd=PAPER_DIR,
    )
    shutil.copy2(MANUSCRIPT_PDF, PAPER_DIR / MANUSCRIPT_PDF_NAME)
    run(["python3", "paper/scripts/generate_supplement.py"])
    run(
        [
            "latexmk",
            "-pdf",
            "-interaction=nonstopmode",
            "-halt-on-error",
            "-outdir=build",
            "supplementary-appendix.tex",
        ],
        cwd=PAPER_DIR,
    )
    shutil.copy2(SUPPLEMENT_PDF, PAPER_DIR / "supplementary-appendix.pdf")


def excluded_path(relative: Path) -> bool:
    # The UK event history has its own protocol, data and replication package.
    if any(part.startswith(("uk-declaration-", "uk_declaration_", "check_uk_declaration_",
                            "test_uk_declaration_", "build_uk_declaration_")) for part in relative.parts):
        return True
    if any(part in EXCLUDED_PARTS for part in relative.parts):
        return True
    if relative.name in EXCLUDED_NAMES:
        return True
    if any(part == ".env" or part.startswith((".env.", "credentials.local.")) or part in {".secrets", ".direnv", ".envrc", ".netrc", ".pypirc", ".npmrc", "credentials.local"}
           for part in relative.parts):
        return True
    return relative.is_absolute() or ".." in relative.parts or relative.suffix.lower() in {
        ".pem", ".key", ".keystore", ".p8", ".p12", ".pfx", ".jks", ".mobileprovision", ".zip"
    }


def should_include(path: Path) -> bool:
    relative = path.relative_to(ROOT)
    if excluded_path(relative) or path.is_symlink():
        return False
    if (
            relative.parts
            and relative.parts[0] == "reports"
            and any(relative.name.endswith(suffix) for suffix in REVIEW_REPLICATION_EXCLUDED_REPORT_SUFFIXES)
    ):
        return False
    if relative.parts[0] in REPLICATION_PREFIXES:
        return not any(str(relative).endswith(suffix) for suffix in EXCLUDED_SUFFIXES)
    return False


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def anonymize_metadata(original: dict[str, bytes]) -> dict[str, bytes]:
    """Project the provenance graph onto anonymous revision names in memory only.

    The execution log is the ledger of public Git IDs. Keep all links between
    checkpoints and substitute only their IDs and dependent SHA-256 references.
    Leave numbers, dates, source data, executable code and statistics intact.
    """
    log = original.get("docs/historical-benchmark-execution-log.md", b"")
    tick = bytes([96])
    revision = re.compile(tick + rb"([0-9a-f]{40}|[0-9a-f]{7})" + tick)
    labels = {}
    for value in revision.findall(log):
        labels.setdefault(value[:7], f"review-revision-{len(labels)+1:02}".encode())
    for name, data in original.items():
        if name.startswith("docs/historical-benchmark-") and name.endswith(".md"):
            for value in revision.findall(data):
                labels.setdefault(value[:7], f"review-revision-{len(labels)+1:02}".encode())

    def substitute(match: re.Match) -> bytes:
        value = match[1]
        if value[:7] not in labels:
            raise ValueError("unrecognized historical revision in review metadata")
        return match[0].replace(value, labels[value[:7]])

    transformed = dict(original)
    field = re.compile(rb'"(?:baseline|acquisition)Revision"\s*:\s*"([a-f0-9]{40})"')
    for name, data in original.items():
        if name.endswith(".json"):
            transformed[name] = field.sub(substitute, data)
        elif name.startswith("docs/historical-benchmark-") and name.endswith(".md"):
            transformed[name] = revision.sub(substitute, data)

    # Resolve dependencies to a fixed point, each time starting from the
    # projected text rather than treating a provisional hash as an input.
    sha = re.compile(rb"(?<![a-f0-9])[a-f0-9]{64}(?![a-f0-9])")
    direct = transformed.copy()
    for _ in range(len(original) + 1):
        replacements = {digest(original[n]).encode(): digest(data).encode()
                        for n, data in transformed.items() if original[n] != data}
        updated = {n: sha.sub(lambda m: replacements.get(m[0], m[0]), data)
                   for n, data in direct.items()}
        if updated == transformed:
            break
        transformed = updated
    else:
        raise ValueError("cyclic review provenance")
    return {name: value for name, value in transformed.items() if value != original[name]}


def review_files(files: list[Path]) -> dict[str, bytes]:
    metadata = {p.relative_to(ROOT).as_posix(): p.read_bytes() for p in files
                if p.suffix in {".md", ".json"}}
    updates = anonymize_metadata(metadata)
    marker = ROOT / "review-provenance.json"
    if not updates and marker.is_file():
        previous = json.loads(marker.read_text())
        for name, record in previous["files"].items():
            if name not in metadata or digest(metadata[name]) != record["reviewSha256"]:
                raise ValueError(f"changed projected metadata: {name}")
        updates[marker.name] = marker.read_bytes()
    elif updates:
        provenance = {
            "scope": "Anonymous copies replace Git IDs with checkpoint labels and update dependent hashes. "
                     "Original source hashes below identify unredacted records, not a new forecast freeze. "
                     "Source data, dates, computations and estimates are unchanged.",
            "files": {n: {"originalSha256": digest(metadata[n]), "reviewSha256": digest(v)}
                      for n, v in updates.items()},
        }
        updates[marker.name] = (json.dumps(provenance, indent=2, sort_keys=True) + "\n").encode()
    return updates


def write_zip(path: Path, files: list[Path], *, flatten: bool = False,
              replacements: dict[str, bytes] | None = None) -> None:
    contents = {p.name if flatten else p.relative_to(ROOT).as_posix(): p for p in files}
    if len(contents) != len(files) or any(not p.is_file() or p.is_symlink() for p in files):
        raise ValueError("missing, duplicate or linked archive input")
    replacements = replacements or {}
    hashes = []
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        def add(name: str, data: bytes) -> None:
            entry = zipfile.ZipInfo(name, (2000, 1, 1, 0, 0, 0))
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED)
        for name in sorted(contents.keys() | replacements.keys()):
            data = replacements[name] if name in replacements else contents[name].read_bytes()
            add(name, data)
            hashes.append(f"{digest(data)}  {name}\n")
        add("SHA256SUMS", "".join(hashes).encode())


def check_checksums(archive: zipfile.ZipFile) -> None:
    names = archive.namelist()
    if len(names) != len(set(names)) or "SHA256SUMS" not in names:
        raise ValueError("missing checksum file or duplicate ZIP members")
    expected = "".join(f"{digest(archive.read(name))}  {name}\n"
                       for name in sorted(names) if name != "SHA256SUMS")
    if archive.read("SHA256SUMS") != expected.encode():
        raise ValueError("archive checksum mismatch")


def leak_markers() -> list[bytes]:
    home = Path.home()
    candidates = [
        "/" + "Users" + "/",
        "/" + "home" + "/",
        "/" + "Volumes" + "/",
        "/" + "var" + "/folders/",
        home.as_posix() if len(home.parts) > 2 else "",
        home.name if len(home.name) >= 9 and home.name not in {"administrator", "codespace"} else "",
        "git@" + "github.com",
    ]
    return [candidate.encode("utf-8") for candidate in candidates if candidate]


def validate_zip(path: Path) -> None:
    bad_names: list[str] = []
    leaked: list[str] = []
    markers = leak_markers()
    with zipfile.ZipFile(path) as archive:
        for name in archive.namelist():
            if (
                    excluded_path(Path(name))
                    or any(name.endswith(suffix) for suffix in EXCLUDED_SUFFIXES)
            ):
                bad_names.append(name)
                continue
            with archive.open(name) as compressed:
                if name.endswith(".gz"):
                    with gzip.GzipFile(fileobj=compressed) as decoded:
                        found = contains_marker(decoded, markers)
                else:
                    found = contains_marker(compressed, markers)
                if found:
                    leaked.append(name)
    if bad_names or leaked:
        details = []
        if bad_names:
            details.append("excluded archive entries: " + ", ".join(bad_names[:12]))
        if leaked:
            details.append("local path or identity markers in: " + ", ".join(leaked[:12]))
        raise SystemExit(f"{path.relative_to(ROOT)} failed anonymous-bundle validation; " + "; ".join(details))


def contains_marker(stream, markers: list[bytes], chunk_size: int = 1024 * 1024) -> bool:
    """Inspect decoded content with bounded memory, including markers across chunk boundaries."""
    overlap = max((len(marker) for marker in markers), default=1) - 1
    tail = b""
    while chunk := stream.read(chunk_size):
        data = tail + chunk
        if any(marker in data for marker in markers):
            return True
        tail = data[-overlap:] if overlap else b""
    return False


def validate_review_bundle(path: Path) -> None:
    expected = {
        "anonymous-manuscript.pdf",
        "supplementary-appendix.pdf",
        "source-files.zip",
        "replication-package.zip",
        "excluded-large-artifacts.txt",
        "README.md",
        "SHA256SUMS",
    }
    with zipfile.ZipFile(path) as archive:
        check_checksums(archive)
        names = set(archive.namelist())
    if names != expected:
        missing = sorted(expected - names)
        extra = sorted(names - expected)
        raise SystemExit(
            f"{path.relative_to(ROOT)} has unexpected entries; "
            f"missing={missing}, extra={extra}"
        )


def replication_files() -> list[Path]:
    return sorted(path for path in ROOT.rglob("*") if path.is_file() and should_include(path))


def excluded_large_artifacts() -> list[Path]:
    reports_dir = ROOT / "reports"
    return sorted(
        path
        for path in reports_dir.glob("constitutional-review-*")
        if path.is_file() and any(path.name.endswith(suffix) for suffix in REVIEW_REPLICATION_EXCLUDED_REPORT_SUFFIXES)
    )


def write_readme() -> Path:
    readme = SUBMISSION_DIR / "README.md"
    readme.write_text(
        """# What Counts as an Institutional Advantage in Constitutional Review?

Read `anonymous-manuscript.pdf` with `supplementary-appendix.pdf`.
`source-files.zip` contains both editable documents. For a stand-alone
typesetting check extract that ZIP and follow `paper/TEMPLATE-SHIM-NOTICE.md`.
The LaTeX article class is standard. No journal class or network is required.

## Independent reproduction

Extract `replication-package.zip` into a different empty directory.
Each archive includes `SHA256SUMS`. From the replication root run

```sh
shasum -a 256 -c SHA256SUMS
make ci
make historical-replication
make historical-scores-check historical-analysis-check historical-analysis-validation-check paper-historical-check
make paper-pdf-check
make submission-bundle
```

Use Make, a JDK supporting release 21, Python 3.11 or later (standard library),
TeX Live including latexmk and pdfLaTeX, Poppler and ImageMagick with PDF support.
For matched runtime strings use OpenJDK 25. The original benchmark used
Python 3.14.7 and the December reproduction used 3.15.3. Allow several GB of
free space. Run serially. All commands above run offline.

`make ci` checks the supplied historical evidence, regenerates the earlier
campaigns including validation cases and intervals, audits comparative
denominators and builds both documents. Individual paper targets assume the
campaign intervals have already been regenerated. `make historical-replication`
also reruns the complete 6,240-docket study, raw audit and statistical analysis.
`excluded-large-artifacts.txt` lists large local campaign and historical
outputs omitted from the ZIP. Compare estimates, data and rendered pages.
PDF timestamps and runtime identification can differ.

## Evidence and scope

- Start with `docs/comparative-claims.csv`, `docs/comparative-search-log.md`
  and `docs/comparative-measurement-addendum.md`. The addendum identifies
  post-estimate checks. The main text and appendix retain the initial results.
- `config/historical-benchmark/` records seeds, the protocol, fitted forecasts,
  locks and contrasts. See the exposure record and execution log in `docs/`.
  Preserve the first evaluation. Do not run acquisition or freeze targets
  intended for the original sequence.
- `data/historical/source-registry.json` lists source versions, URLs and
  hashes. The distributor's originals remain outside the archive. The
  optional all-field revision audit requires both pinned SCDB ZIPs.
  See `data/historical/README.md` if automated downloads are unavailable.
  Then run `make historical-sources historical-benchmark-check`.
- `review-provenance.json` documents anonymization. Review labels replace
  public Git revisions and referring digests are updated consistently.
  Original and review checksums identify every affected file. Dates,
  observations, training, forecasts, results and code are unchanged.
  These labels preserve ordering evidence within the record. They do not
  independently timestamp the freeze.
- The article and its supporting analysis stand on their own. No companion
  event history or additional simulator is needed to reproduce them.
""",
        encoding="utf-8",
    )
    return readme


def main() -> None:
    parser = argparse.ArgumentParser(description="Build or validate the anonymous JLC submission bundle.")
    parser.add_argument(
        "--check-pdfs-only",
        action="store_true",
        help="refresh manuscript and supplement PDFs without writing submission ZIPs",
    )
    args = parser.parse_args()

    refresh_pdfs()
    ensure_inputs()
    if args.check_pdfs_only:
        print("PDF refresh check passed.")
        return

    SUBMISSION_DIR.mkdir(parents=True, exist_ok=True)

    manuscript_target = SUBMISSION_DIR / "anonymous-manuscript.pdf"
    supplement_target = SUBMISSION_DIR / "supplementary-appendix.pdf"
    shutil.copy2(MANUSCRIPT_PDF, manuscript_target)
    shutil.copy2(SUPPLEMENT_PDF, supplement_target)

    source_files = [
        ROOT / "paper" / MANUSCRIPT_TEX_NAME,
        ROOT / "paper" / "supplementary-appendix.tex",
        ROOT / "paper" / "model-appendix.tex",
        ROOT / "paper" / "TEMPLATE-SHIM-NOTICE.md",
        ROOT / "paper" / "README.md",
        ROOT / "paper" / "jlc-submission-checklist.md",
        ROOT / "paper" / "figure-placement-audit.md",
        *sorted((ROOT / "paper" / "figures").glob("*.tex")),
        *sorted((ROOT / "paper" / "tables").glob("*.tex")),
        *sorted((ROOT / "paper" / "scripts").glob("*.py")),
        ROOT / "paper" / "references.bib",
        ROOT / "paper" / "accessibility-descriptions.md",
    ]
    source_zip = SUBMISSION_DIR / "source-files.zip"
    files = replication_files()
    replacements = review_files(files)
    source_names = {p.relative_to(ROOT).as_posix() for p in source_files}
    write_zip(source_zip, source_files, replacements={n: data for n, data in replacements.items() if n in source_names})
    validate_zip(source_zip)

    replication_zip = SUBMISSION_DIR / "replication-package.zip"
    write_zip(replication_zip, files, replacements=replacements)
    validate_zip(replication_zip)
    for path in [replication_zip, source_zip]:
        with zipfile.ZipFile(path) as archive:
            check_checksums(archive)

    readme = write_readme()
    excluded_artifacts = SUBMISSION_DIR / "excluded-large-artifacts.txt"
    excluded_artifacts.write_text(
        "\n".join(
            [
                "# Generated artifacts excluded from the anonymous review ZIP",
                "",
                "Original-campaign files are generated by `make campaign`, `make paired-campaign`, `make validation-check`, and `make sensitivity-check`; historical raw files by `make historical-replication`.",
                "They should be included in the final public replication deposit or supplied separately if requested during review.",
                "",
                *(
                    f"{path.relative_to(ROOT)}\t{path.stat().st_size / (1024 * 1024):.1f} MB"
                    for path in excluded_large_artifacts()
                ),
                "",
            ]
        ),
        encoding="utf-8",
    )
    bundle_zip = SUBMISSION_DIR / "jlc-review-bundle.zip"
    write_zip(
        bundle_zip,
        [manuscript_target, supplement_target, source_zip, replication_zip, readme, excluded_artifacts],
        flatten=True,
    )
    validate_review_bundle(bundle_zip)

    (SUBMISSION_DIR / "SHA256SUMS").write_text("".join(
        f"{digest(p.read_bytes())}  {p.name}\n" for p in sorted([
            manuscript_target, supplement_target, source_zip, replication_zip, readme, excluded_artifacts, bundle_zip])))
    manifest = SUBMISSION_DIR / "manifest.txt"
    manifest.write_text(
        "\n".join(
            [
                "anonymous-manuscript.pdf",
                "supplementary-appendix.pdf",
                "source-files.zip",
                "replication-package.zip",
                "excluded-large-artifacts.txt",
                "jlc-review-bundle.zip",
                "SHA256SUMS",
                "README.md",
                "",
            ]
        ),
        encoding="utf-8",
    )
    print(f"Wrote {bundle_zip.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
