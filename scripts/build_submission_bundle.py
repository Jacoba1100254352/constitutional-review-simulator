#!/usr/bin/env python3
"""Assemble and validate anonymous JLC review and replication bundles."""

from __future__ import annotations

import argparse
import gzip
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


def should_include(path: Path) -> bool:
    relative = path.relative_to(ROOT)
    # The UK event history has its own protocol, data and replication package.
    if any(part.startswith(("uk-declaration-", "uk_declaration_", "check_uk_declaration_",
                            "test_uk_declaration_", "build_uk_declaration_")) for part in relative.parts):
        return False
    if any(part in EXCLUDED_PARTS for part in relative.parts):
        return False
    if relative.name in EXCLUDED_NAMES:
        return False
    if any(part == ".env" or part.startswith(".env.") or part in {".secrets", ".direnv", "credentials.local"}
           for part in relative.parts):
        return False
    if (
            relative.parts
            and relative.parts[0] == "reports"
            and any(relative.name.endswith(suffix) for suffix in REVIEW_REPLICATION_EXCLUDED_REPORT_SUFFIXES)
    ):
        return False
    if any(str(relative).startswith(prefix) for prefix in REPLICATION_PREFIXES):
        return not any(str(relative).endswith(suffix) for suffix in EXCLUDED_SUFFIXES)
    return False


def write_zip(path: Path, files: list[Path], *, flatten: bool = False) -> None:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for file_path in files:
            archive_name = file_path.name if flatten else file_path.relative_to(ROOT)
            archive.write(file_path, archive_name)


def leak_markers() -> list[bytes]:
    home = Path.home()
    candidates = [
        "/" + "Users" + "/",
        home.as_posix(),
        home.name,
        "git@" + "github.com",
    ]
    return [candidate.encode("utf-8") for candidate in candidates if candidate]


def validate_zip(path: Path) -> None:
    bad_names: list[str] = []
    leaked: list[str] = []
    markers = leak_markers()
    with zipfile.ZipFile(path) as archive:
        for name in archive.namelist():
            parts = Path(name).parts
            if (
                    any(part in EXCLUDED_PARTS for part in parts)
                    or Path(name).name in EXCLUDED_NAMES
                    or any(name.endswith(suffix) for suffix in EXCLUDED_SUFFIXES)
            ):
                bad_names.append(name)
                continue
            if name.endswith(".zip"):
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
    }
    with zipfile.ZipFile(path) as archive:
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
        """# Journal of Law and Courts Review Bundle

This directory was generated by `make submission-bundle`.

Files:

- `anonymous-manuscript.pdf`: main manuscript for anonymous review.
- `supplementary-appendix.pdf`: compact technical appendix for review.
- `source-files.zip`: editable LaTeX source for the manuscript and appendix.
  Both documents use the standard article class. See `TEMPLATE-SHIM-NOTICE.md`
  in the paper directory for the standalone build.
- `replication-package.zip`: Java source, configuration, calibration source observations, court-profile index and benchmark cards, empirical platform coverage/readiness/source-gap/candidate-verification/source-acquisition/source-promotion reports, compact aggregate reports, provenance manifests, and reproduction commands.
- `excluded-large-artifacts.txt`: raw case-level, object-level, historical shared-docket/segment, and interval outputs omitted from the review ZIP to keep the upload practical; regenerate with the listed `make` commands.
- `jlc-review-bundle.zip`: single upload bundle containing the PDFs and the two ZIP archives.

The archive is intended for anonymous review. Repository metadata, IDE files, build directories, and local machine paths are excluded.

## Reproduction order

Prerequisites: a JDK supporting release-21 compilation, Python 3.11 or later
(standard library only), Make, latexmk/pdfLaTeX, Poppler, and ImageMagick with
PDF support. The recorded historical run used OpenJDK 25 and Python 3.14.7;
these are the verified runtime versions for exact-byte comparisons. A different
Java runtime also changes the runtime identity stored in the study manifest.

Extract `replication-package.zip` and run `make ci` from its root to regenerate
the omitted original-campaign raw and interval outputs before rebuilding manuscript tables and
PDFs. Running `make paper` or `make paper-check` before regenerating campaign
intervals will encounter intentionally omitted inputs.

The historical benchmark retains its protocol, train-only forecasts, minimal
source-hashed data derivatives and immutable first evaluation. The original
download cache is excluded. `make historical-scores-check` verifies the frozen
test offline. For the full original-field revision audit, run
`make historical-sources historical-benchmark-check`; this reacquires only
the pinned public releases and verifies their original hashes. Do not rerun
the original acquisition or forecast-freeze commands after the test was opened.

`make historical-replication` regenerates the registered institutional grid,
independently audits its raw cases and objects, and rebuilds and validates
the paired and normative-weight analyses.
`make historical-study-check` verifies the retained aggregate/stream evidence
without large raw exports. `make historical-analysis-check
historical-analysis-validation-check` verifies the retained statistical
analysis. These retained-output checks also run in `make ci`; full historical
regeneration is a separate, longer operation. The manuscript and supplementary
historical tables are generated from this evidence, not refitted models.
See the execution record for completed gates and remaining milestone work.

For a lighter review build using the supplied tables and figures, change into
`paper/` and run `latexmk -pdf -outdir=build constitutional-review-design-stress-test.tex`
and `latexmk -pdf -outdir=build supplementary-appendix.tex`. This compiles the
included manuscript sources without rerunning the simulations.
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

    if SUBMISSION_DIR.exists():
        shutil.rmtree(SUBMISSION_DIR)
    SUBMISSION_DIR.mkdir(parents=True)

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
        *sorted((ROOT / "paper" / "figures").glob("*.tex")),
        *sorted((ROOT / "paper" / "tables").glob("*.tex")),
        *sorted((ROOT / "paper" / "scripts").glob("*.py")),
        ROOT / "paper" / "references.bib",
        ROOT / "paper" / "accessibility-descriptions.md",
    ]
    source_zip = SUBMISSION_DIR / "source-files.zip"
    write_zip(source_zip, [path for path in source_files if path.exists()])
    validate_zip(source_zip)

    replication_zip = SUBMISSION_DIR / "replication-package.zip"
    write_zip(replication_zip, replication_files())
    validate_zip(replication_zip)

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
                "README.md",
                "",
            ]
        ),
        encoding="utf-8",
    )
    print(f"Wrote {bundle_zip.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
