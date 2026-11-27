import tempfile
import unittest
import zipfile
import json
from pathlib import Path

from scripts.audit_dataset import AuditConfig, SOURCE_URL, _write_outputs, acquire, audit_archive, sha256, validate_source_urls


SUBGROUP_PATHS = {
    "positive_deceptive": ("positive_polarity", "deceptive_from_MTurk", "d"),
    "positive_truthful": ("positive_polarity", "truthful_from_TripAdvisor", "t"),
    "negative_deceptive": ("negative_polarity", "deceptive_from_MTurk", "d"),
    "negative_truthful": ("negative_polarity", "truthful_from_Web", "t"),
}


def corpus_zip(path: Path, *, omit=None, extra=(), content_by_group=None, filename="{label}_hotela_1.txt"):
    omit = set(omit or ())
    content_by_group = content_by_group or {}
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("op_spam_v1.4/README.md", "Corpus README\nThis work is licensed under the Creative Commons Attribution-NonCommercial-ShareAlike 3.0 Unported License.\nPlease cite the appropriate associated paper.\n")
        archive.writestr("op_spam_v1.4/LICENSE", "Synthetic test licence")
        for group, (polarity, source, label) in SUBGROUP_PATHS.items():
            if group in omit:
                continue
            name = filename.format(label=label)
            archive.writestr(f"op_spam_v1.4/{polarity}/{source}/fold1/{name}", content_by_group.get(group, f"A distinct review for {group}."))
        for name, body in extra:
            archive.writestr(name, body)


class AuditDatasetTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.config = AuditConfig(expected_reviews_per_subgroup=1, expected_hotels=("hotela",), expected_folds=1)

    def tearDown(self):
        self.temp.cleanup()

    def audit(self, **kwargs):
        archive = self.root / "corpus.zip"
        corpus_zip(archive, **kwargs)
        return audit_archive(archive, self.config)

    def test_valid_archive_structure_and_four_subgroups(self):
        result = self.audit()
        self.assertTrue(result["summary"]["passed"], result["findings"])
        self.assertEqual(result["expected_vs_observed"]["observed_reviews"], 4)
        self.assertTrue(result["archive"]["zip_valid"])
        self.assertEqual(result["archive"]["entry_count"], 6)

    def test_missing_expected_subgroup_is_reported(self):
        result = self.audit(omit={"negative_truthful"})
        codes = {item["code"] for item in result["findings"]}
        self.assertIn("subgroup_count_mismatch", codes)

    def test_unexpected_subgroup_label_or_entry_is_rejected(self):
        result = self.audit(extra=(("op_spam_v1.4/negative_polarity/truthful_from_Unknown/fold1/t_hotel_a_1.txt", b"text"),))
        self.assertIn("unexpected_archive_entry", {item["code"] for item in result["findings"]})

    def test_missing_review_file_is_reported_by_count(self):
        result = self.audit(omit={"positive_deceptive"})
        self.assertIn("subgroup_count_mismatch", {item["code"] for item in result["findings"]})

    def test_incorrect_filename_is_reported(self):
        result = self.audit(filename="bad-name.txt")
        self.assertIn("invalid_filename", {item["code"] for item in result["findings"]})

    def test_filename_counter_must_match_expected_per_hotel_sequence(self):
        result = self.audit(filename="{label}_hotela_2.txt")
        self.assertIn("filename_index_mismatch", {item["code"] for item in result["findings"]})

    def test_empty_and_whitespace_reviews_are_reported(self):
        result = self.audit(content_by_group={"positive_deceptive": b"", "positive_truthful": b" \n\t"})
        codes = {item["code"] for item in result["findings"]}
        self.assertIn("empty_review", codes)
        self.assertIn("whitespace_only_review", codes)

    def test_unexpected_encoding_and_control_bytes_are_flagged(self):
        result = self.audit(content_by_group={"positive_deceptive": b"text\x00bad\x81"})
        self.assertIn("suspicious_text", {item["code"] for item in result["findings"]})
        rec = next(item for item in result["text_integrity"]["records"] if item["subgroup"] == "positive_deceptive")
        self.assertIn(rec["encoding"], {"cp1252", "latin-1"})

    def test_exact_and_cross_subgroup_duplicates_use_hashes(self):
        shared = "same exact text"
        result = self.audit(content_by_group={"positive_deceptive": shared, "negative_truthful": shared})
        duplicates = result["duplicates"]["exact_text"]
        self.assertEqual(len(duplicates), 1)
        self.assertEqual(duplicates[0]["count"], 2)
        self.assertEqual(set(duplicates[0]["subgroups"]), {"positive_deceptive", "negative_truthful"})
        self.assertNotIn(shared, str(result))

    def test_exact_duplicate_group_reports_hotel_and_fold_boundaries(self):
        shared = "same exact text"
        result = self.audit(content_by_group={"positive_deceptive": shared, "negative_truthful": shared})
        group = result["duplicates"]["exact_text"][0]
        self.assertEqual(group["hotels"], ["hotela"])
        self.assertEqual(group["folds"], ["fold1"])
        self.assertFalse(group["crosses_hotel_boundary"])
        self.assertFalse(group["crosses_fold_boundary"])

    def test_exact_duplicate_group_flags_cross_hotel_and_fold_boundaries(self):
        records = {
            "one": [{"text_sha256": "same", "archive_path": "a", "subgroup": "positive_truthful", "hotel": "hotela", "fold": "fold1"}],
            "two": [{"text_sha256": "same", "archive_path": "b", "subgroup": "positive_truthful", "hotel": "hotelb", "fold": "fold2"}],
        }
        from scripts.audit_dataset import _duplicates
        group = _duplicates(records, "text_sha256")[0]
        self.assertEqual(group["count"], 2)
        self.assertEqual(group["hotels"], ["hotela", "hotelb"])
        self.assertEqual(group["folds"], ["fold1", "fold2"])
        self.assertTrue(group["crosses_hotel_boundary"])
        self.assertTrue(group["crosses_fold_boundary"])

    def test_normalized_duplicates_are_reported_without_cleaning_source(self):
        result = self.audit(content_by_group={"positive_deceptive": "Same  text", "negative_truthful": "same text"})
        duplicates = result["duplicates"]["normalized_text"]
        self.assertEqual(len(duplicates), 1)
        self.assertEqual(duplicates[0]["count"], 2)
        self.assertEqual(result["expected_vs_observed"]["observed_reviews"], 4)

    def test_unrecognized_hotel_identifier_is_reported(self):
        result = self.audit(filename="{label}_unknown_1.txt")
        self.assertIn("unknown_hotel", {item["code"] for item in result["findings"]})

    def test_invalid_fold_metadata_is_reported(self):
        archive = self.root / "bad-fold.zip"
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("op_spam_v1.4/README.md", "readme")
            z.writestr("op_spam_v1.4/LICENSE", "license")
            for polarity, source, label in SUBGROUP_PATHS.values():
                z.writestr(f"op_spam_v1.4/{polarity}/{source}/fold0/{label}_hotela_1.txt", "text")
        result = audit_archive(archive, self.config)
        codes = {item["code"] for item in result["findings"]}
        self.assertIn("invalid_fold", codes)
        self.assertIn("fold_metadata_mismatch", codes)

    def test_unexpected_archive_entries_are_reported(self):
        result = self.audit(extra=(("op_spam_v1.4/unexpected.bin", b"unexpected"),))
        self.assertIn("unexpected_archive_entry", {item["code"] for item in result["findings"]})

    def test_unexpected_archive_directories_are_reported(self):
        result = self.audit(extra=(("op_spam_v1.4/extra/nested/", b""),))
        self.assertIn("unexpected_archive_entry", {item["code"] for item in result["findings"]})

    def test_unsafe_archive_path_is_rejected_before_reading(self):
        archive = self.root / "unsafe.zip"
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("../escape.txt", "must not extract")
        result = audit_archive(archive, self.config)
        self.assertIn("unsafe_archive_entry", {item["code"] for item in result["findings"]})

    def test_malformed_zip_is_rejected(self):
        archive = self.root / "malformed.zip"
        archive.write_bytes(b"not a zip file")
        with self.assertRaises(ValueError):
            audit_archive(archive, self.config)

    def test_source_url_validation_allows_only_original_host(self):
        validate_source_urls(SOURCE_URL, SOURCE_URL)
        with self.assertRaises(ValueError):
            validate_source_urls("https://example.org/corpus.zip", "https://example.org/corpus.zip")
        with self.assertRaises(ValueError):
            validate_source_urls(SOURCE_URL, "https://mirror.example.org/corpus.zip")

    def test_acquire_reuses_matching_existing_archive_without_redownloading(self):
        archive = self.root / "existing.zip"
        metadata = self.root / "acquisition.json"
        corpus_zip(archive)
        payload = archive.read_bytes()
        with zipfile.ZipFile(archive) as z:
            entries = [{"path": item.filename, "size_bytes": item.file_size,
                        "compressed_size_bytes": item.compress_size, "is_directory": item.is_dir()}
                       for item in z.infolist()]
        existing_metadata = {"sha256": sha256(payload), "requested_url": SOURCE_URL, "final_url": SOURCE_URL,
                             "http_status": 200, "archive_size_bytes": len(payload), "entries": entries}
        metadata.write_text(json.dumps(existing_metadata), encoding="utf-8")
        self.assertEqual(acquire(archive, metadata), existing_metadata)
        self.assertEqual(archive.read_bytes(), payload)

    def test_acquire_rejects_archive_that_does_not_match_metadata(self):
        archive = self.root / "existing.zip"
        metadata = self.root / "acquisition.json"
        archive.write_bytes(b"archive")
        metadata.write_text(json.dumps({"sha256": "0" * 64, "requested_url": SOURCE_URL,
                                        "final_url": SOURCE_URL, "http_status": 200,
                                        "archive_size_bytes": 7}), encoding="utf-8")
        with self.assertRaises(ValueError):
            acquire(archive, metadata)

    def test_audit_json_core_is_deterministic(self):
        archive = self.root / "corpus.zip"
        corpus_zip(archive)
        first = audit_archive(archive, self.config)
        second = audit_archive(archive, self.config)
        self.assertEqual(first, second)
        output = self.root / "output"
        report = self.root / "report.md"
        _write_outputs(first, output, report)
        first_json, first_report = (output / "audit.json").read_bytes(), report.read_bytes()
        _write_outputs(second, output, report)
        self.assertEqual((output / "audit.json").read_bytes(), first_json)
        self.assertEqual(report.read_bytes(), first_report)

    def test_archive_provenance_hash_and_inventory_are_checked(self):
        archive = self.root / "corpus.zip"
        corpus_zip(archive)
        with zipfile.ZipFile(archive) as z:
            entries = [{"path": item.filename, "size_bytes": item.file_size,
                        "compressed_size_bytes": item.compress_size, "is_directory": item.is_dir()}
                       for item in z.infolist()]
        metadata = self.root / "acquisition.json"
        record = {"requested_url": SOURCE_URL, "final_url": SOURCE_URL, "http_status": 200,
                  "sha256": sha256(archive.read_bytes()), "archive_size_bytes": archive.stat().st_size,
                  "entries": entries}
        metadata.write_text(json.dumps(record), encoding="utf-8")
        self.assertTrue(audit_archive(archive, self.config, metadata)["summary"]["passed"])
        record["sha256"] = "0" * 64
        metadata.write_text(json.dumps(record), encoding="utf-8")
        result = audit_archive(archive, self.config, metadata)
        self.assertIn("provenance_hash_mismatch", {item["code"] for item in result["findings"]})


if __name__ == "__main__":
    unittest.main()
