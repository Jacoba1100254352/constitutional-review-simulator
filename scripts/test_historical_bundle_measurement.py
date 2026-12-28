"""Keep new historical replication evidence available without caches or private inputs."""

import gzip
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import build_submission_bundle as bundle
from build_submission_bundle import ROOT, should_include


class HistoricalBundleMeasurementTests(unittest.TestCase):
    def test_locked_inputs_and_small_evidence_are_included(self):
        for name in ("config/historical-benchmark/protocol-v1.json",
                     "config/historical-benchmark/forecasts-2025.json",
                     "data/historical/SCDB_2025_01-docket.csv",
                     "data/historical/SCDB_2026_01-docket.csv",
                     "reports/constitutional-review-historical-benchmark-v1-first-evaluation.json",
                     "reports/constitutional-review-historical-robustness-v1-runs.csv.gz",
                     "reports/constitutional-review-historical-robustness-v1-raw-audit.json"):
            with self.subTest(name=name):
                self.assertTrue(should_include(ROOT / name))

    def test_companion_study_is_separate(self):
        for name in ("data/uk-declaration-remedy/events.csv",
                     "docs/uk-declaration-remedy-protocol.md",
                     "scripts/uk_declaration_snapshots.py",
                     "scripts/check_uk_declaration_register.py",
                     "scripts/test_uk_declaration_analysis.py",
                     "reports/uk-declaration-remedy/assessment.csv"):
            with self.subTest(name=name):
                self.assertFalse(should_include(ROOT / name))

    def test_download_cache_and_large_raw_exports_are_excluded(self):
        for name in ("data/historical/source-cache/SCDB_2026_01.zip",
                     "reports/constitutional-review-historical-robustness-v1-cases.csv.gz",
                     "reports/constitutional-review-historical-robustness-v1-objects.csv.gz",
                     "reports/constitutional-review-historical-robustness-v1-dockets.csv.gz",
                     "reports/constitutional-review-historical-robustness-v1-segments.csv.gz"):
            with self.subTest(name=name):
                self.assertFalse(should_include(ROOT / name))

    def test_local_private_configuration_and_build_metadata_are_excluded(self):
        for name in ("data/.env", "config/.env.local", "data/.secrets/source-key",
                     "data/credentials.local/source-key", "paper/build/result.pdf", "paper/result.pdf",
                     "src/.idea/module.iml", "scripts/__pycache__/module.pyc"):
            with self.subTest(name=name):
                self.assertFalse(should_include(ROOT / name))

    def test_decoded_compressed_identity_marker_is_rejected(self):
        with tempfile.TemporaryDirectory(prefix="anonymous-bundle-test-") as raw:
            root = Path(raw)
            path = root / "review.zip"
            with patch.object(bundle, "ROOT", root), patch.object(bundle, "leak_markers", return_value=[b"private-identity-fixture"]):
                for payload, expected_failure in ((b"public,fixture\n", False), (b"private-identity-fixture\n", True)):
                    with zipfile.ZipFile(path, "w") as archive:
                        archive.writestr("reports/retained.csv.gz", gzip.compress(payload, mtime=0))
                    if expected_failure:
                        with self.assertRaisesRegex(SystemExit, "identity markers"):
                            bundle.validate_zip(path)
                    else:
                        bundle.validate_zip(path)

    def test_projection_only_rewrites_revision_links_and_dependent_hashes(self):
        checkpoint = b"a1b2c3d" + b"0" * 33
        original = b'{"baselineRevision": "' + checkpoint + b'", "score": 0.002}'
        lock = bundle.digest(original).encode()
        log = "docs/historical-benchmark-execution-log.md"
        sources = {
            log: b"Checkpoint " + bytes([96]) + checkpoint[:7] + bytes([96]),
            "protocol.json": original, "lock.json": lock,
            "parent.json": bundle.digest(lock).encode(), "unchanged.json": b'{"score": 0.002}',
        }
        updates = bundle.anonymize_metadata(sources)
        self.assertNotIn("unchanged.json", updates)
        self.assertEqual(sources["protocol.json"], original)
        self.assertIn(b"review-revision-01", updates[log])
        self.assertEqual(updates["protocol.json"], original.replace(checkpoint, b"review-revision-01"))
        self.assertEqual(updates["lock.json"], bundle.digest(updates["protocol.json"]).encode())
        self.assertEqual(updates["parent.json"], bundle.digest(updates["lock.json"]).encode())
        self.assertEqual(bundle.anonymize_metadata(sources | updates), {})

    def test_sensitive_paths_are_rejected_even_if_ignored_in_checkout(self):
        for name in ("data/.envrc", "scripts/.npmrc", "docs/client.p12", "reports/access.key",
                     "paper/results.zip", "data/credentials.local.backup", "scripts/.netrc",
                     "config/.env.local", "data/.direnv/file", "docs-extra/private.txt"):
            self.assertFalse(should_include(ROOT / name), name)

    def test_archive_checksums_fail_on_mutation(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            archive, file = root / "review.zip", root / "test.txt"
            file.write_bytes(b"original")
            with patch.object(bundle, "ROOT", root):
                bundle.write_zip(archive, [file])
            with zipfile.ZipFile(archive) as z:
                bundle.check_checksums(z)
                old = z.read("SHA256SUMS")
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr("SHA256SUMS", old)
                z.writestr("test.txt", b"modified")
            with zipfile.ZipFile(archive) as z, self.assertRaisesRegex(ValueError, "checksum mismatch"):
                bundle.check_checksums(z)

    def test_marker_split_across_read_chunks_is_detected(self):
        self.assertTrue(bundle.contains_marker(io.BytesIO(b"aaaa-private-identity-fixture-bbbb"), [b"private-identity-fixture"], 8))
        self.assertFalse(bundle.contains_marker(io.BytesIO(b"public fixture"), [b"private-identity-fixture"], 8))


if __name__ == "__main__":
    unittest.main()
