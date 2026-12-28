"""Build the standalone UK note and its local, anonymous replication packet."""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path

from check_uk_declaration_note import CLAIMS, NOTE, REPORT, check
from check_uk_declaration_register import DATA, ROOT, load_register, require

OUT = ROOT / "review-local/uk-declaration-remedy"
GUIDE = ROOT / "docs/uk-declaration-rebuild.md"
TOOLS = ("check_uk_declaration_register", "uk_declaration_snapshots", "uk_declaration_study",
         "uk_declaration_mapping", "uk_declaration_crosscheck", "test_uk_declaration_study",
         "check_uk_declaration_note", "build_uk_declaration_bundle")
READ = """# When did UK law remedy an incompatibility?

Read uk-declaration-remedy.pdf for the findings. Extract
uk-declaration-replication.zip separately and open its README.md for
the editable note, source records, claims, verification and rebuild commands.
The inner and outer SHA256SUMS files verify the files at their own level.

The note is retrospective. The observed enactments come from two proceedings.
A paired forecast comparison is unavailable. The legal interpretations have
not had independent human review.
"""


def sha(data):
    return hashlib.sha256(data).hexdigest()


def checksums(files):
    return "".join(f"{sha(data)}  {name}\n" for name, data in sorted(files.items())).encode()


def package(files):
    """Use stable member order, dates and permissions, including the nested archive."""
    payload = {**files, "SHA256SUMS": checksums(files)}
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(payload.items()):
            require(not Path(name).is_absolute() and ".." not in Path(name).parts, "Unsafe path")
            member = zipfile.ZipInfo(name, date_time=(2000, 1, 1, 0, 0, 0))
            member.external_attr = 0o100644 << 16
            archive.writestr(member, data, compress_type=zipfile.ZIP_DEFLATED)
    result = output.getvalue()
    with zipfile.ZipFile(io.BytesIO(result)) as archive:
        require(archive.testzip() is None and set(archive.namelist()) == set(payload), "Bad ZIP")
        require(all(archive.read(k) == v for k, v in payload.items()), "Payload mismatch")
    return result


def inputs():
    manifest = json.loads((REPORT / "manifest.json").read_text(encoding="utf-8"))
    paths = [DATA / "README.md", NOTE, GUIDE, CLAIMS, ROOT / "docs/uk-declaration-search-log.md",
             REPORT / "manifest.json", REPORT / "README.md", REPORT / "simulator-audit.json",
             REPORT / "reference-crosscheck.json", ROOT / "config/calibration-targets.csv",
             ROOT / "config/context/country-year-context.csv"]
    for part in ("inputs", "outputs"):
        for name, expected in manifest[part].items():
            path = (ROOT if part == "inputs" else REPORT) / name
            require(path.resolve().is_relative_to(ROOT) and sha(path.read_bytes()) == expected,
                    f"Study hash mismatch for {name}")
            paths.append(path)
    paths.extend(ROOT / "scripts" / (name + ".py") for name in TOOLS)
    paths.extend((ROOT / "config/calibration").glob("*.csv"))
    paths.extend((ROOT / "src/main/java").rglob("*.java"))
    guide = GUIDE.read_text(encoding="utf-8").replace("](../", "](").replace(
        "](uk-declaration-", "](docs/uk-declaration-")
    files = {"README.md": guide.encode()}
    for path in sorted(set(paths)):
        require(path.resolve() == path and path.is_relative_to(ROOT) and
                path.suffix in {".csv", ".json", ".md", ".tex", ".py", ".java"},
                f"Review package path {path.name}")
        name = path.relative_to(ROOT).as_posix()
        raw = path.read_bytes()
        require(not any(part.startswith(".") for part in path.parts[len(ROOT.parts):])
                and str(ROOT).encode() not in raw, f"Review private material in {name}")
        files[name] = raw
    for link in re.findall(r"\]\(([^)]+)\)", guide):
        require(link.startswith("https://") or link in files, f"Missing guide link {link}")
    return files


def typeset():
    with tempfile.TemporaryDirectory(prefix="uk-note-") as folder:
        env = dict(os.environ, SOURCE_DATE_EPOCH="1798416000", FORCE_SOURCE_DATE="1", TZ="UTC")
        result = subprocess.run(["latexmk", "-pdf", "-interaction=nonstopmode", "-halt-on-error",
                                 "-outdir=" + folder, NOTE.name], cwd=NOTE.parent, env=env,
                                capture_output=True, text=True, errors="replace")
        require(result.returncode == 0, result.stdout[-1600:] + result.stderr[-800:])
        log = (Path(folder) / (NOTE.stem + ".log")).read_text(encoding="utf-8", errors="replace")
        require(not re.search(r"Overfull|undefined citations|undefined references", log), "Check TeX log")
        return (Path(folder) / (NOTE.stem + ".pdf")).read_bytes()


def main():
    load_register()
    check()
    contents = inputs()
    review = {"README.md": READ.encode(), NOTE.stem + ".pdf": typeset(),
              "uk-declaration-replication.zip": package(contents)}
    published = {**review, "uk-declaration-review.zip": package(review)}
    OUT.mkdir(parents=True, exist_ok=True)
    for name, data in {**published, "SHA256SUMS": checksums(published)}.items():
        (OUT / name).write_bytes(data)
    print(f"Wrote {len(contents)} replication files and the note to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
