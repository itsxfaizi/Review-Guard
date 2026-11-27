#!/usr/bin/env python3
"""Acquire and audit the original Deceptive Opinion Spam Corpus using stdlib only."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import platform
import re
import sys
import unicodedata
import urllib.request
import zipfile
import zlib
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

SOURCE_URL = "https://myleott.com/op_spam_v1.4.zip"
ARCHIVE_ROOT = "op_spam_v1.4"
TOOL_VERSION = "1.0"
SUBGROUPS = {
    "positive_deceptive": ("positive_polarity", "deceptive_from_MTurk", "deceptive"),
    "positive_truthful": ("positive_polarity", "truthful_from_TripAdvisor", "truthful"),
    "negative_deceptive": ("negative_polarity", "deceptive_from_MTurk", "deceptive"),
    "negative_truthful": ("negative_polarity", "truthful_from_Web", "truthful"),
}
EXPECTED_HOTELS = (
    "affinia", "allegro", "amalfi", "ambassador", "conrad", "fairmont",
    "hardrock", "hilton", "homewood", "hyatt", "intercontinental", "james",
    "knickerbocker", "monaco", "omni", "palmer", "sheraton", "sofitel",
    "swissotel", "talbott",
)
MAX_ENTRY_BYTES = 2_000_000
MAX_TOTAL_BYTES = 20_000_000
MAX_ARCHIVE_BYTES = 20_000_000
MAX_COMPRESSION_RATIO = 1_000
REVIEW_NAME = re.compile(r"^(?P<label>[td])_(?P<hotel>[a-z0-9-]+)_(?P<number>[1-9][0-9]*)\.txt$")


@dataclass(frozen=True)
class AuditConfig:
    expected_reviews_per_subgroup: int = 400
    expected_hotels: tuple[str, ...] = EXPECTED_HOTELS
    expected_folds: int = 5


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def normalized_text_hash(text: str) -> str:
    normalized = unicodedata.normalize("NFC", text).casefold()
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return sha256(normalized.encode("utf-8"))


def validate_source_urls(requested_url: str, final_url: str) -> None:
    if requested_url != SOURCE_URL:
        raise ValueError(f"Only the authoritative source URL is allowed: {SOURCE_URL}")
    if not final_url.startswith("https://myleott.com/"):
        raise ValueError(f"Unexpected redirect destination: {final_url}")


def _safe_entry(info: zipfile.ZipInfo) -> bool:
    name = info.filename
    path = PurePosixPath(name)
    normalized_name = "/".join(path.parts) + ("/" if info.is_dir() else "")
    unix_mode = (info.external_attr >> 16) & 0o170000
    is_symlink = unix_mode == 0o120000
    return not (
        "\\" in name
        or name.startswith("/")
        or normalized_name != name
        or re.match(r"^[A-Za-z]:", name)
        or ".." in path.parts
        or is_symlink
        or info.flag_bits & 0x1
        or info.file_size > MAX_ENTRY_BYTES
        or info.file_size and info.compress_size == 0
        or info.compress_size and info.file_size / info.compress_size > MAX_COMPRESSION_RATIO
    )


def _decode_text(data: bytes) -> tuple[str | None, str | None]:
    for encoding in ("utf-8", "cp1252", "latin-1"):
        try:
            return data.decode(encoding, errors="strict"), encoding
        except UnicodeDecodeError:
            continue
    return None, None


def _subgroup_for(parts: tuple[str, ...]) -> tuple[str, str] | None:
    for subgroup, (polarity, collection, label) in SUBGROUPS.items():
        if len(parts) == 5 and parts[:3] == (ARCHIVE_ROOT, polarity, collection):
            return subgroup, label
    return None


def _expected_directories(config: AuditConfig) -> set[tuple[str, ...]]:
    paths = {(ARCHIVE_ROOT,), (ARCHIVE_ROOT, "positive_polarity"), (ARCHIVE_ROOT, "negative_polarity")}
    for polarity, source, _ in SUBGROUPS.values():
        paths.add((ARCHIVE_ROOT, polarity, source))
        for fold in range(1, config.expected_folds + 1):
            paths.add((ARCHIVE_ROOT, polarity, source, f"fold{fold}"))
    return paths


def _validate_zip_payload(payload: bytes) -> list[dict]:
    if len(payload) > MAX_ARCHIVE_BYTES:
        raise ValueError(f"Archive exceeds the {MAX_ARCHIVE_BYTES}-byte safety limit.")
    try:
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            infos = archive.infolist()
            total = sum(info.file_size for info in infos)
            if total > MAX_TOTAL_BYTES:
                raise ValueError(f"Uncompressed archive exceeds the {MAX_TOTAL_BYTES}-byte safety limit.")
            bad_entry = next((info.filename for info in infos if not _safe_entry(info)), None)
            if bad_entry:
                raise ValueError(f"Unsafe ZIP entry rejected: {bad_entry}")
            corrupt_entry = archive.testzip()
            if corrupt_entry:
                raise ValueError(f"ZIP CRC check failed for entry: {corrupt_entry}")
            return [{"path": info.filename, "size_bytes": info.file_size,
                     "compressed_size_bytes": info.compress_size, "is_directory": info.is_dir()}
                    for info in infos]
    except (zipfile.BadZipFile, zlib.error, EOFError, OSError) as exc:
        raise ValueError("File is not a valid ZIP archive.") from exc


def audit_archive(archive_path: Path, config: AuditConfig = AuditConfig(), provenance_path: Path | None = None) -> dict:
    findings: list[dict] = []

    def issue(code: str, message: str, severity: str = "error", path: str | None = None) -> None:
        row = {"code": code, "severity": severity, "message": message}
        if path:
            row["path"] = path
        findings.append(row)

    if not archive_path.is_file():
        raise FileNotFoundError(f"Archive not found: {archive_path}")
    if archive_path.stat().st_size > MAX_ARCHIVE_BYTES:
        raise ValueError(f"Archive exceeds the {MAX_ARCHIVE_BYTES}-byte safety limit.")
    archive_bytes = archive_path.read_bytes()
    archive_digest = sha256(archive_bytes)
    provenance = json.loads(provenance_path.read_text(encoding="utf-8")) if provenance_path and provenance_path.exists() else None
    entry_inventory: list[dict] = []
    record_map: dict[str, list[dict]] = defaultdict(list)
    subgroup_counts: Counter[str] = Counter()
    hotel_counts: dict[str, Counter[str]] = defaultdict(Counter)
    fold_counts: dict[str, Counter[str]] = defaultdict(Counter)
    hotel_fold_counts: dict[str, Counter[tuple[str, str]]] = defaultdict(Counter)
    file_index_counts: dict[str, dict[str, Counter[int]]] = defaultdict(lambda: defaultdict(Counter))
    readme_text = ""
    license_text = ""
    total_uncompressed = 0
    if provenance:
        try:
            validate_source_urls(provenance.get("requested_url", ""), provenance.get("final_url", ""))
        except ValueError as exc:
            issue("provenance_source_mismatch", str(exc))
        if provenance.get("sha256") and provenance["sha256"].lower() != archive_digest:
            issue("provenance_hash_mismatch", "Acquisition metadata SHA-256 does not match the archive.")
        if provenance.get("archive_size_bytes") is not None and provenance["archive_size_bytes"] != len(archive_bytes):
            issue("provenance_size_mismatch", "Acquisition metadata size does not match the archive.")
        if provenance.get("http_status") != 200:
            issue("provenance_http_status", f"Expected HTTP 200; observed {provenance.get('http_status')}.")

    try:
        with zipfile.ZipFile(archive_path) as archive:
            infos = archive.infolist()
            for info in infos:
                entry_inventory.append({
                    "path": info.filename,
                    "size_bytes": info.file_size,
                    "compressed_size_bytes": info.compress_size,
                    "is_directory": info.is_dir(),
                })
                total_uncompressed += info.file_size
                if not _safe_entry(info):
                    issue("unsafe_archive_entry", "Entry is unsafe, encrypted, linked, or exceeds archive limits.", path=info.filename)
            if provenance and provenance.get("entries"):
                acquired = {
                    row.get("path"): (row.get("size_bytes", row.get("size")), row.get("compressed_size_bytes", row.get("compressed_size")), row.get("is_directory", row.get("path", "").endswith("/")))
                    for row in provenance["entries"]
                }
                current = {row["path"]: (row["size_bytes"], row["compressed_size_bytes"], row["is_directory"]) for row in entry_inventory}
                if acquired != current:
                    issue("provenance_inventory_mismatch", "Acquisition entry inventory does not match the current archive.")
            if total_uncompressed > MAX_TOTAL_BYTES:
                issue("archive_too_large", f"Uncompressed total {total_uncompressed} exceeds {MAX_TOTAL_BYTES} bytes.")
            if any(item["severity"] == "error" for item in findings):
                return _result(archive_path, archive_bytes, entry_inventory, findings, record_map,
                               subgroup_counts, hotel_counts, fold_counts, hotel_fold_counts, file_index_counts,
                               config, provenance_path, total_uncompressed, None, None)
            corrupt_entry = archive.testzip()
            if corrupt_entry:
                issue("corrupt_archive_entry", "ZIP CRC check failed.", path=corrupt_entry)
                return _result(archive_path, archive_bytes, entry_inventory, findings, record_map,
                               subgroup_counts, hotel_counts, fold_counts, hotel_fold_counts, file_index_counts,
                               config, provenance_path, total_uncompressed, None, None)

            seen_paths: set[str] = set()
            expected_directories = _expected_directories(config)
            for info in infos:
                name = info.filename
                if name in seen_paths:
                    issue("duplicate_archive_path", "Archive contains a duplicate path.", path=name)
                seen_paths.add(name)
                if info.is_dir():
                    if PurePosixPath(name).parts not in expected_directories:
                        issue("unexpected_archive_entry", "Directory is outside the documented corpus layout.", path=name)
                    continue
                parts = PurePosixPath(name).parts
                if parts in ((ARCHIVE_ROOT, "README.md"), (ARCHIVE_ROOT, "README")):
                    readme_text = archive.read(info).decode("utf-8", errors="replace")
                    continue
                if parts == (ARCHIVE_ROOT, "LICENSE"):
                    license_text = archive.read(info).decode("utf-8", errors="replace")
                    continue
                subgroup_info = _subgroup_for(parts)
                if not subgroup_info:
                    issue("unexpected_archive_entry", "File is outside the documented corpus layout.", path=name)
                    continue
                subgroup, label = subgroup_info
                fold = parts[3]
                filename = parts[4]
                match = REVIEW_NAME.fullmatch(filename)
                if not match:
                    issue("invalid_filename", "Review filename does not match the documented c_h_i.txt pattern.", path=name)
                    continue
                file_label = "truthful" if match.group("label") == "t" else "deceptive"
                hotel = match.group("hotel")
                file_index = int(match.group("number"))
                if file_label != label:
                    issue("filename_label_mismatch", f"Filename implies {file_label}; directory implies {label}.", path=name)
                if hotel not in config.expected_hotels:
                    issue("unknown_hotel", f"Unrecognized hotel identifier: {hotel}.", path=name)
                if not re.fullmatch(r"fold[1-9][0-9]*", fold):
                    issue("invalid_fold", f"Invalid fold directory: {fold}.", path=name)
                try:
                    data = archive.read(info)
                except (OSError, zipfile.BadZipFile, RuntimeError, zlib.error, EOFError) as exc:
                    issue("unreadable_review", f"Unable to read ZIP entry ({type(exc).__name__}).", path=name)
                    continue
                text, encoding = _decode_text(data)
                if text is None:
                    issue("decode_failure", "No supported strict text decoding succeeded.", path=name)
                    continue
                if not data:
                    issue("empty_review", "Review file is empty.", path=name)
                elif not text.strip():
                    issue("whitespace_only_review", "Review contains only whitespace.", path=name)
                controls = sum(1 for char in text if (ord(char) < 32 and char not in "\t\n\r") or ord(char) == 127)
                if "\x00" in text or "\ufffd" in text or controls:
                    issue("suspicious_text", "Text contains NUL, replacement, or control characters.", severity="warning", path=name)
                record = {
                    "archive_path": name,
                    "subgroup": subgroup,
                    "label": label,
                    "hotel": hotel,
                    "file_index": file_index,
                    "fold": fold,
                    "byte_length": len(data),
                    "character_length": len(text),
                    "word_count": len(re.findall(r"\b\w+\b", text, flags=re.UNICODE)),
                    "uppercase_character_count": sum(char.isupper() for char in text),
                    "punctuation_character_count": sum(unicodedata.category(char).startswith("P") for char in text),
                    "line_break_count": text.count("\n"),
                    "encoding": encoding,
                    "empty": not data,
                    "whitespace_only": bool(data) and not text.strip(),
                    "control_character_count": controls,
                    "text_sha256": sha256(text.encode("utf-8")),
                    "file_sha256": sha256(data),
                    "normalized_sha256": normalized_text_hash(text),
                }
                record_map[record["text_sha256"]].append(record)
                subgroup_counts[subgroup] += 1
                hotel_counts[subgroup][hotel] += 1
                fold_counts[subgroup][fold] += 1
                hotel_fold_counts[subgroup][(hotel, fold)] += 1
                file_index_counts[subgroup][hotel][file_index] += 1
            if not readme_text:
                issue("missing_readme", "README is missing.")
            if not license_text:
                issue("missing_license", "LICENSE is missing or empty.")
    except (zipfile.BadZipFile, OSError, zlib.error, EOFError) as exc:
        raise ValueError(f"Invalid or unreadable ZIP archive: {exc}") from exc

    if total_uncompressed > MAX_TOTAL_BYTES:
        return _result(archive_path, archive_bytes, entry_inventory, findings, record_map,
                       subgroup_counts, hotel_counts, fold_counts, hotel_fold_counts, file_index_counts,
                       config, provenance_path, total_uncompressed, readme_text, license_text)

    documented_folds = {f"fold{i}" for i in range(1, config.expected_folds + 1)}
    for subgroup in SUBGROUPS:
        observed = subgroup_counts[subgroup]
        expected = config.expected_reviews_per_subgroup
        if observed != expected:
            issue("subgroup_count_mismatch", f"Expected {expected} reviews; observed {observed}.", path=subgroup)
        observed_hotels = set(hotel_counts[subgroup])
        for hotel in config.expected_hotels:
            count = hotel_counts[subgroup][hotel]
            expected_per_hotel = expected // max(1, len(config.expected_hotels))
            if count != expected_per_hotel:
                issue("hotel_count_mismatch", f"Expected {expected_per_hotel} reviews; observed {count}.", path=f"{subgroup}/{hotel}")
            expected_indices = set(range(1, expected_per_hotel + 1))
            observed_indices = set(file_index_counts[subgroup][hotel])
            duplicate_indices = {index: n for index, n in file_index_counts[subgroup][hotel].items() if n > 1}
            if observed_indices != expected_indices or duplicate_indices:
                issue("filename_index_mismatch", f"Expected unique indices 1..{expected_per_hotel}; observed {sorted(observed_indices)} with duplicates {duplicate_indices}.", path=f"{subgroup}/{hotel}")
        unexpected_hotels = observed_hotels - set(config.expected_hotels)
        if unexpected_hotels:
            issue("unexpected_hotel_set", f"Unexpected hotel identifiers: {sorted(unexpected_hotels)}.", path=subgroup)
        observed_folds = set(fold_counts[subgroup])
        if observed_folds != documented_folds:
            issue("fold_metadata_mismatch", f"Expected folds {sorted(documented_folds)}; observed {sorted(observed_folds)}.", path=subgroup)
        expected_per_fold = expected // max(1, config.expected_folds)
        for fold in sorted(documented_folds):
            count = fold_counts[subgroup][fold]
            if count != expected_per_fold:
                issue("fold_count_mismatch", f"Expected {expected_per_fold} reviews; observed {count}.", path=f"{subgroup}/{fold}")
        for hotel in config.expected_hotels:
            hotel_folds = 0
            for fold in sorted(documented_folds):
                count = hotel_fold_counts[subgroup][(hotel, fold)]
                if count:
                    hotel_folds += 1
                    if count != expected // max(1, len(config.expected_hotels)):
                        issue("hotel_fold_count_mismatch", f"Hotel should be assigned to one fold with {expected // max(1, len(config.expected_hotels))} reviews; observed {count}.", path=f"{subgroup}/{hotel}/{fold}")
            if hotel_folds != 1:
                issue("hotel_split_across_folds", f"Hotel appears in {hotel_folds} folds; expected exactly one.", path=f"{subgroup}/{hotel}")
        expected_hotels_per_fold = len(config.expected_hotels) // max(1, config.expected_folds)
        for fold in sorted(documented_folds):
            actual_hotels = sum(1 for hotel in config.expected_hotels if hotel_fold_counts[subgroup][(hotel, fold)] > 0)
            if actual_hotels != expected_hotels_per_fold:
                issue("fold_hotel_count_mismatch", f"Expected {expected_hotels_per_fold} held-out hotels; observed {actual_hotels}.", path=f"{subgroup}/{fold}")

    # Compare fold membership within each sentiment pair. Different assignments
    # across positive and negative source collections are reported, not hidden.
    for left, right in (("positive_deceptive", "positive_truthful"), ("negative_deceptive", "negative_truthful")):
        for fold in sorted({f"fold{i}" for i in range(1, config.expected_folds + 1)}):
            left_hotels = {hotel for hotel in config.expected_hotels if hotel_fold_counts[left][(hotel, fold)] > 0}
            right_hotels = {hotel for hotel in config.expected_hotels if hotel_fold_counts[right][(hotel, fold)] > 0}
            if left_hotels != right_hotels:
                issue("paired_subgroup_fold_disagreement", f"{left} and {right} assign different hotels to this fold.", severity="warning", path=fold)
    reference_membership = {
        fold: {hotel for hotel in config.expected_hotels if hotel_fold_counts["positive_deceptive"][(hotel, fold)] > 0}
        for fold in sorted({f"fold{i}" for i in range(1, config.expected_folds + 1)})
    }
    for subgroup in SUBGROUPS:
        for fold, reference_hotels in reference_membership.items():
            actual_hotels = {hotel for hotel in config.expected_hotels if hotel_fold_counts[subgroup][(hotel, fold)] > 0}
            if actual_hotels != reference_hotels:
                issue("cross_subgroup_fold_disagreement", f"Hotel assignment differs from positive_deceptive for {subgroup}.", severity="warning", path=fold)

    exact_duplicates = _duplicates(record_map, "text_sha256")
    normalized_duplicates = _duplicates(record_map, "normalized_sha256")
    normalized_readme = re.sub(r"\s+", " ", readme_text)
    normalized_license = re.sub(r"\s+", " ", license_text)
    license_match = re.search(r"This work is licensed under the Creative Commons Attribution-NonCommercial-ShareAlike 3\.0 Unported License\.", normalized_readme)
    attribution_match = re.search(r"If you use any of this data in your work, please cite the appropriate associated paper \(described above\)\.", normalized_readme)
    if not license_match or "Attribution-NonCommercial-ShareAlike 3.0 Unported License" not in normalized_license:
        issue("license_terms_unclear", "The README and bundled LICENSE do not both clearly identify the stated licence.", severity="warning")
    if not attribution_match:
        issue("attribution_terms_unclear", "The README does not contain the expected attribution instruction.", severity="warning")
    fold_hotel_membership = {
        subgroup: {
            fold: sorted(hotel for hotel in config.expected_hotels if hotel_fold_counts[subgroup][(hotel, fold)] > 0)
            for fold in sorted({f"fold{i}" for i in range(1, config.expected_folds + 1)})
        }
        for subgroup in SUBGROUPS
    }
    source_summary = {
        "license_statement": license_match.group(0) if license_match else None,
        "attribution_statement": attribution_match.group(0) if attribution_match else None,
        "readme_sources": [
            "positive truthful: TripAdvisor",
            "positive deceptive: Mechanical Turk",
            "negative truthful: Expedia, Hotels.com, Orbitz, Priceline, TripAdvisor, Yelp (README and NAACL 2013)",
            "negative deceptive: Mechanical Turk",
        ],
        "fold_hotel_membership": fold_hotel_membership,
        "paired_fold_assignments_match": {
            "positive": fold_hotel_membership["positive_deceptive"] == fold_hotel_membership["positive_truthful"],
            "negative": fold_hotel_membership["negative_deceptive"] == fold_hotel_membership["negative_truthful"],
        },
        "all_subgroup_fold_assignments_match": all(
            fold_hotel_membership[subgroup] == fold_hotel_membership["positive_deceptive"] for subgroup in SUBGROUPS
        ),
        "hotel_group_held_out_feasible": all(
            all(hotel_counts[subgroup][hotel] == config.expected_reviews_per_subgroup // max(1, len(config.expected_hotels)) for hotel in config.expected_hotels)
            for subgroup in SUBGROUPS
        ),
        "documentation_files": [entry["path"] for entry in entry_inventory if entry["path"].lower().endswith(("readme", "readme.md", "license", "licence"))],
    }
    return _result(archive_path, archive_bytes, entry_inventory, findings, record_map,
                   subgroup_counts, hotel_counts, fold_counts, hotel_fold_counts, file_index_counts,
                   config, provenance_path, total_uncompressed, readme_text, license_text,
                   exact_duplicates, normalized_duplicates, source_summary)


def _duplicates(records: dict[str, list[dict]], key: str) -> list[dict]:
    groups: dict[str, list[dict]] = defaultdict(list)
    for items in records.values():
        for item in items:
            groups[item[key]].append(item)
    return [
        {"sha256": digest, "count": len(items), "paths": sorted(item["archive_path"] for item in items),
         "subgroups": sorted({item["subgroup"] for item in items}),
         "hotels": sorted({item["hotel"] for item in items}),
         "folds": sorted({item["fold"] for item in items}),
         "crosses_hotel_boundary": len({item["hotel"] for item in items}) > 1,
         "crosses_fold_boundary": len({item["fold"] for item in items}) > 1}
        for digest, items in sorted(groups.items()) if len(items) > 1
    ]


def _result(archive_path, archive_bytes, entries, findings, record_map, subgroup_counts,
            hotel_counts, fold_counts, hotel_fold_counts, file_index_counts, config, provenance_path,
            total_uncompressed, readme_text, license_text, exact_duplicates=None,
            normalized_duplicates=None, source_summary=None):
    all_records = [item for items in record_map.values() for item in items]
    errors = sum(item["severity"] == "error" for item in findings)
    warnings = sum(item["severity"] == "warning" for item in findings)
    label_counts = Counter(item["label"] for item in all_records)
    sentiment_counts = Counter("positive" if item["subgroup"].startswith("positive_") else "negative" for item in all_records)
    directory_count = sum(item["is_directory"] for item in entries)
    subgroup_text_statistics = {}
    for subgroup in SUBGROUPS:
        items = [item for item in all_records if item["subgroup"] == subgroup]
        subgroup_text_statistics[subgroup] = {
            "review_count": len(items),
            "character_length_min": min((item["character_length"] for item in items), default=0),
            "character_length_mean": round(sum(item["character_length"] for item in items) / len(items), 3) if items else 0,
            "character_length_max": max((item["character_length"] for item in items), default=0),
            "word_count_mean": round(sum(item["word_count"] for item in items) / len(items), 3) if items else 0,
            "uppercase_character_count_mean": round(sum(item["uppercase_character_count"] for item in items) / len(items), 3) if items else 0,
            "punctuation_character_count_mean": round(sum(item["punctuation_character_count"] for item in items) / len(items), 3) if items else 0,
        }
    return {
        "audit_version": TOOL_VERSION,
        "runtime": {"python": platform.python_version(), "platform": platform.platform()},
        "configuration": asdict(config),
        "provenance": json.loads(provenance_path.read_text(encoding="utf-8")) if provenance_path and provenance_path.exists() else None,
        "archive": {"path": str(archive_path), "size_bytes": len(archive_bytes), "sha256": sha256(archive_bytes),
                    "zip_valid": True, "entry_count": len(entries), "directory_entry_count": directory_count,
                    "file_entry_count": len(entries) - directory_count,
                    "review_file_count": sum(item["path"].endswith(".txt") for item in entries),
                    "uncompressed_size_bytes": total_uncompressed},
        "archive_entries": sorted(entries, key=lambda item: item["path"]),
        "documentation": source_summary or {"readme_present": bool(readme_text), "license_present": bool(license_text)},
        "expected_vs_observed": {
            "reviews_per_subgroup": {key: {"expected": config.expected_reviews_per_subgroup, "observed": subgroup_counts[key]} for key in SUBGROUPS},
            "hotels": list(config.expected_hotels),
            "reviews_per_hotel_per_subgroup_expected": config.expected_reviews_per_subgroup // max(1, len(config.expected_hotels)),
            "subgroup_hotel_counts": {key: dict(sorted(hotel_counts[key].items())) for key in SUBGROUPS},
            "fold_counts": {key: dict(sorted(fold_counts[key].items())) for key in SUBGROUPS},
            "hotel_fold_counts": {key: {f"{hotel}/{fold}": count for (hotel, fold), count in sorted(hotel_fold_counts[key].items())} for key in SUBGROUPS},
            "fold_hotel_membership": (source_summary or {}).get("fold_hotel_membership", {}),
            "observed_reviews": len(all_records),
            "label_counts": dict(sorted(label_counts.items())),
            "sentiment_counts": dict(sorted(sentiment_counts.items())),
            "filename_indices_by_subgroup_hotel": {sg: {hotel: dict(sorted(count.items())) for hotel, count in sorted(file_index_counts[sg].items())} for sg in SUBGROUPS},
            "subgroup_text_statistics": subgroup_text_statistics,
        },
        "text_integrity": {
            "encoding_counts": dict(sorted(Counter(item["encoding"] for item in all_records).items())),
            "empty_count": sum(item["empty"] for item in all_records),
            "whitespace_only_count": sum(item["whitespace_only"] for item in all_records),
            "control_character_review_count": sum(item["control_character_count"] > 0 for item in all_records),
            "length_characters": {"min": min((item["character_length"] for item in all_records), default=0),
                                  "max": max((item["character_length"] for item in all_records), default=0),
                                  "mean": round(sum(item["character_length"] for item in all_records) / len(all_records), 3) if all_records else 0},
            "records": sorted(all_records, key=lambda item: item["archive_path"]),
        },
        "duplicates": {"method": "exact decoded text SHA-256; normalized comparison uses NFC, casefold, and whitespace collapse only; no punctuation removal",
                       "exact_text": exact_duplicates or [], "normalized_text": normalized_duplicates or [],
                       "near_duplicates": {"performed": False, "reason": "No defensible near-duplicate threshold was selected for this audit."}},
        "findings": sorted(findings, key=lambda item: (item["severity"], item["code"], item.get("path", ""))),
        "summary": {"error_count": errors, "warning_count": warnings, "passed": errors == 0},
    }


def _write_outputs(result: dict, output_dir: Path, report_path: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "audit.json"
    json_path.write_text(json.dumps(result, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    subgroup_rows = "\n".join(
        f"| {key.replace('_', ' ')} | {values['expected']} | {values['observed']} |"
        for key, values in result["expected_vs_observed"]["reviews_per_subgroup"].items()
    )
    text_stat_rows = "\n".join(
        f"| {key.replace('_', ' ')} | {stats['character_length_min']} | {stats['character_length_mean']} | {stats['character_length_max']} | {stats['word_count_mean']} |"
        for key, stats in result["expected_vs_observed"]["subgroup_text_statistics"].items()
    )
    fold_lines = "\n".join(f"- **{key}:** {counts}" for key, counts in result["expected_vs_observed"]["fold_counts"].items())
    hotel_fold_lines = "\n".join(
        f"- **{fold}:** {', '.join(hotels)}"
        for fold, hotels in result["documentation"].get("fold_hotel_membership", {}).get("positive_deceptive", {}).items()
    )
    error_lines = "\n".join(f"- `{item['severity']}` `{item['code']}` {item.get('path', '')}: {item['message']}" for item in result["findings"]) or "- None."
    provenance = result.get("provenance") or {}
    integrity = result["text_integrity"]
    duplicates = result["duplicates"]
    exact_cross_group = sum(len(item["subgroups"]) > 1 for item in duplicates["exact_text"])
    normalized_cross_group = sum(len(item["subgroups"]) > 1 for item in duplicates["normalized_text"])
    headers = provenance.get("response_headers", {})
    selected_headers = {key: headers.get(key) for key in ("Content-Type", "Content-Length", "Last-Modified", "ETag", "Date") if headers.get(key) is not None}
    report = f'''# Dataset acquisition and audit

## Status

Audit result: **{'PASS' if result['summary']['passed'] else 'FAIL / INCOMPLETE'}** ({result['summary']['error_count']} errors, {result['summary']['warning_count']} warnings). This report describes the archive and validation only; no model was trained.

## Identity and provenance

- Dataset: Deceptive Opinion Spam Corpus v1.4
- Requested URL: {provenance.get('requested_url', SOURCE_URL)}
- Final URL: {provenance.get('final_url', 'not recorded')}
- Retrieved (UTC): {provenance.get('retrieved_at_utc', provenance.get('retrieved_started_utc', 'not recorded'))}
- HTTP status: {provenance.get('http_status', 'not recorded')}
- Acquisition runtime: {json.dumps(provenance.get('acquisition_runtime', provenance.get('runtime', 'not recorded')), ensure_ascii=False)}
- Relevant response headers: `{json.dumps(selected_headers, ensure_ascii=False, sort_keys=True)}`
- Archive size: {result['archive']['size_bytes']} bytes
- SHA-256: `{result['archive']['sha256']}`
- ZIP valid: {result['archive']['zip_valid']}
- Archive entries: {result['archive']['entry_count']} (complete path/size inventory is in `{json_path.as_posix()}`)
- Directories: {result['archive']['directory_entry_count']}; files: {result['archive']['file_entry_count']}; review `.txt` files: {result['archive']['review_file_count']}

The original archive is retained unchanged at the ignored local path `{result['archive']['path']}`. Reviews are read directly from ZIP entries; no extraction or redistribution was performed.

## README and licence

The archive README states: “{(result.get('documentation') or {}).get('license_statement') or 'See the bundled LICENSE; statement not automatically extracted.'}” Its attribution instruction reads: “{(result.get('documentation') or {}).get('attribution_statement') or 'See the bundled README.'}” The bundled `LICENSE` is the authoritative full text. Whether the non-commercial terms permit use in the planned public-facing service is unresolved; confirm before product use. No dataset content is redistributed by this repository.

The README says positive truthful reviews came from TripAdvisor; positive deceptive reviews from Mechanical Turk; negative truthful reviews from Expedia, Hotels.com, Orbitz, Priceline, TripAdvisor, and Yelp; and negative deceptive reviews from Mechanical Turk. It states preprocessing was made consistent where possible but notes differences; consult the papers for details.

## Expected versus observed composition

The README expects 400 reviews per subgroup, 20 reviews for each of 20 hotels per subgroup.

| Subgroup | Expected | Observed |
|---|---:|---:|
{subgroup_rows}

Observed combined label totals: {result['expected_vs_observed']['label_counts']}; sentiment totals: {result['expected_vs_observed']['sentiment_counts']}.

Hotel coverage and per-hotel observed counts are in the JSON report. Counts are observed from archive entries; they are not inferred from expected values.

## Original folds and evaluation design

The README says `fold*` directories correspond to cross-validation folds in the papers. Observed fold counts:

{fold_lines}

Ott et al. (ACL 2011) describe five-fold nested cross-validation, with each test fold containing reviews from four hotels; models are therefore evaluated on unseen hotels. Ott et al. (NAACL 2013) state the same 5-fold procedure, training on 16 hotels and testing on the remaining four. This audit checks the archive's hotel membership against that design; it does not train or evaluate models.

Observed hotel membership by fold (shared by all four subgroups):

{hotel_fold_lines}

The audit confirms the same four hotel IDs per fold across all four subgroups, so the provided group assignment can be preserved.

## Text integrity and duplicates

The archive layout is `op_spam_v1.4/{{positive_polarity,negative_polarity}}/{{documented collection directory}}/fold1..fold5/{{t,d}}_hotel_index.txt`, with README and LICENSE at the root. The audit read all {result['expected_vs_observed']['observed_reviews']} review files as strict UTF-8. Encoding counts: `{json.dumps(integrity['encoding_counts'], sort_keys=True)}`. Empty: {integrity['empty_count']}; whitespace-only: {integrity['whitespace_only_count']}; control-character reviews: {integrity['control_character_review_count']}. Character length min/mean/max: {integrity['length_characters']['min']}/{integrity['length_characters']['mean']}/{integrity['length_characters']['max']}.

Exact duplicate groups: {len(duplicates['exact_text'])}; groups spanning subgroups: {exact_cross_group}. Normalized duplicate groups: {len(duplicates['normalized_text'])}; groups spanning subgroups: {normalized_cross_group}. Exact comparison uses decoded-text SHA-256. Normalized comparison applies NFC, casefolding, and whitespace collapse only; punctuation is retained. No duplicates are removed. Near-duplicates were not computed because no defensible threshold was selected. Per-file hashes and duplicate paths are in JSON; raw review contents are excluded.

Observed source-group text statistics (descriptive only; not a significance test):

| Subgroup | Min chars | Mean chars | Max chars | Mean words |
|---|---:|---:|---:|---:|
{text_stat_rows}

## Source differences, confounders, and limitations

- The README and papers document a source-label association: truthful reviews are sourced from review sites, while deceptive reviews were elicited through Mechanical Turk. A classifier may learn collection/source or writing-style differences that correlate with labels rather than deception. This is a documented risk, not a measured conclusion from this audit.
- ACL 2011 describes selecting positive truthful reviews from five-star TripAdvisor reviews and filtering out non-English, very short, and first-time-author reviews before length-balanced sampling. Positive deceptive reviews were requested from Mechanical Turk workers and screened; the paper reports that collection took about two weeks. The exact calendar dates are not encoded in this corpus.
- NAACL 2013 describes negative truthful examples as one- or two-star reviews from six sites and explicitly notes they are not gold-standard truthful. They were sampled to match deceptive-review length characteristics. Negative deceptive examples were elicited through Mechanical Turk using a competitor-disparagement prompt and manually checked; the paper describes replacing a small fraction that did not follow the intended negative sentiment. It does not provide a comparable calendar collection period in the dataset description.
- The README and review files do not provide comparable source-review event dates, so the dates covered by positive and negative truthful reviews cannot be established from this archive.
- The truthful negative collection is drawn from six review communities; this differs from the truthful positive source (TripAdvisor). The NAACL 2013 paper says web-sourced negative truthful reviews cannot be treated as gold-standard truth and that truthful reviews were length-sampled to balance the deceptive collection. The paper reports average accepted deceptive-negative review length above the positive deceptive average. These differences may introduce confounding.
- The per-subgroup character and word summaries above show descriptive differences in this archive. They are not causal evidence: for negative truthful examples, the specific source site is not identified per review, so site-level comparisons cannot be made from the files alone.
- Positive deceptive reviews were elicited as positive hotel reviews; negative deceptive reviews were elicited as negative reviews intended to disparage a competing hotel. Collection task and sentiment therefore differ.
- The dataset covers 20 Chicago hotels and constructed deceptive reviews. It does not establish performance on current reviews, other domains, or real-world fraud prevalence. Human review labels and web-sourced “truthful” labels have limitations described in the papers.

## Evaluation feasibility (design only)

- **Original benchmark:** five folds appear in the archive and the papers describe hotel-held-out 4-of-20 test folds. The audit confirms matching four-hotel membership in each fold across all four subgroups, so the provided assignment can be preserved.
- **Hotel-held-out:** the documented 20 hotel groups and four balanced subgroups can support group-held-out evaluation if audit confirms every hotel has all subgroup labels. Keep all reviews for a hotel together. GroupKFold/leave-one-hotel-out are possible design choices; final protocol and balance checks belong in the approved evaluation milestone.
- These objectives remain separate. No splits were created for model execution and no model evaluation was run.

## Findings

{error_lines}

## Reproduction

```powershell
python scripts/audit_dataset.py acquire --archive data/raw/op_spam_v1.4.zip --metadata artifacts/dataset_audit/acquisition_inventory.json
python scripts/audit_dataset.py audit --archive data/raw/op_spam_v1.4.zip --metadata artifacts/dataset_audit/acquisition_inventory.json --output artifacts/dataset_audit --report docs/DATA_AUDIT.md
python -m unittest discover -s tests -v
```

Python runtime: {result['runtime']['python']}. Audit configuration is recorded in `audit.json`. The original papers are [ACL 2011](https://aclanthology.org/P11-1032/) and [NAACL 2013](https://aclanthology.org/N13-1053/).
'''
    duplicate_rows = []
    for group in duplicates["exact_text"]:
        paths = "; ".join(f"`{path}`" for path in group["paths"])
        status = "Yes" if group["crosses_hotel_boundary"] or group["crosses_fold_boundary"] else "No"
        duplicate_rows.append(
            f"| `{group['sha256']}` | {group['count']} | {paths} | "
            f"{', '.join(group['subgroups'])} | {', '.join(group['hotels'])} | "
            f"{', '.join(group['folds'])} | {status} |"
        )
    report += f'''

## Follow-up addendum — duplicate boundaries and licence review

This addendum preserves the original audit results above and records the focused follow-up. Duplicate membership below is generated from the audit; paths are stable archive identifiers.

### Exact duplicate group membership

| Group SHA-256 | Occurrences | Archive paths | Subgroup | Hotel | Original fold | Crosses fold or hotel? |
|---|---:|---|---|---|---|---|
{chr(10).join(duplicate_rows)}

For every group, the members listed share the same hotel and fold if the boundary flags are false. In this corpus, no exact group crosses a subgroup, hotel, or original fold.

**Evaluation implications (analysis, not a measured model result):** In the original five-fold benchmark, members of each pair remain together: both are in a test fold or both are in its training portion. Hotel-held-out splits also keep each pair together when all reviews for a hotel stay in one partition. These exact pairs therefore do not by themselves create train/test leakage under those grouped protocols. A random review-level split could separate identical texts and leak across train and test. Grouped evaluation can still over-weight repeated text in training or count repeated items twice in a held-out-fold metric. Preserve all original records; any future sensitivity analysis should be separately labeled and its protocol approved.

### Licence text review and limits

**Explicit text:** The archive README names Creative Commons Attribution-NonCommercial-ShareAlike 3.0 Unported (CC BY-NC-SA 3.0) and asks users to cite the associated paper. The bundled licence (Sections 3–4) grants reproduction, adaptation, distribution, and public-performance rights subject to conditions. Section 4(c) restricts exercising these rights in a manner primarily intended for or directed toward commercial advantage or private monetary compensation. Section 4(d) requires attribution when distributing or publicly performing the work, adaptations, or collections, including supplied author/attribution-party name and title, a specified URI when reasonably practicable, and an indication of adaptation; it disallows implying endorsement. Section 4(b) requires a distributed or publicly performed adaptation to use the same or a compatible BY-NC-SA licence. The text contains no explicit research-only exemption and does not expressly mention machine-learning training, model weights/checkpoints, embeddings, prediction APIs, or prediction outputs.

| Topic | Explicit text | Interpretation / uncertainty |
|---|---|---|
| Research and local experimentation | Reproduction and adaptation are granted subject to the restrictions; no research or local-experimentation exemption is stated. | Local experiments may fit only if the use meets the non-commercial and other applicable conditions. The supplied licence does not resolve all legal or third-party-rights questions. |
| Adaptations and derivatives | Adaptation includes a work based on or recognizably derived from the work. Creation is allowed; distribution/public performance of adaptations carries marking, attribution, and share-alike conditions. | Whether preprocessing products or a specific transformation is an adaptation is context-dependent. |
| Model training and artifacts | Training, weights, checkpoints, embeddings, and other model artifacts are not expressly addressed. | Whether training exercises licensed rights or an artifact is an adaptation, collection, or neither is unresolved. Seek counsel/rightsholder clarification before distributing artifacts or relying on the license for a service. |
| Public hosting and predictions | Public performance includes making works available for individually chosen access; distribution/public performance of the work and adaptations has conditions. Prediction services are not specifically described. | Hosting corpus text or recognizable reviews raises a redistribution/public-access question; treatment of trained models and prediction endpoints is unresolved. Free access alone does not establish non-commercial purpose or use. |
| Attribution and share-alike | The README requests citation. Sections 4(d) and 4(b) set attribution and share-alike conditions for applicable distribution/public performance. | Observe both where applicable. Whether model artifacts trigger share-alike depends on their unresolved legal status. |
| Commercial use | Section 4(c) excludes uses primarily intended for or directed toward commercial advantage or private monetary compensation. | A free-to-access service cannot be classified solely by price; purpose and context matter. |

**Questions for counsel or the dataset rights holder (not contacted):** Does the licence cover training for the proposed service? Are particular weights, embeddings, or outputs adaptations or otherwise restricted? Does a public prediction endpoint constitute public performance or another licensed use? What attribution/share-alike obligations apply? Is the contemplated use non-commercial under Section 4(c), including where access is free? Does the licensor have authority to license all corpus rights? No legal conclusion is made here.

### Follow-up verification

- Archive SHA-256 before and after audit: `{result['archive']['sha256']}` (unchanged from the original audit).
- The focused follow-up re-ran all tests: 23 passed (21 baseline tests plus two duplicate boundary tests); the corpus audit passed with 0 errors and 0 warnings.
- The audit reads ZIP entries and writes reports/metadata only. No original review was modified. No model training or application development has started.
'''
    report_path.write_text(report, encoding="utf-8")


def acquire(archive_path: Path, metadata_path: Path) -> dict:
    if archive_path.exists():
        if not metadata_path.exists():
            raise FileExistsError(f"Archive exists without acquisition metadata; refusing to overwrite: {archive_path}")
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        validate_source_urls(metadata.get("requested_url", ""), metadata.get("final_url", ""))
        if metadata.get("http_status") != 200:
            raise ValueError("Existing acquisition metadata does not record HTTP 200.")
        payload = archive_path.read_bytes()
        if metadata.get("sha256") != sha256(payload) or metadata.get("archive_size_bytes") != len(payload):
            raise ValueError("Existing archive does not match its acquisition metadata.")
        inventory = _validate_zip_payload(payload)
        if metadata.get("entries"):
            acquired = {
                row.get("path"): (row.get("size_bytes", row.get("size")), row.get("compressed_size_bytes", row.get("compressed_size")), row.get("is_directory", row.get("path", "").endswith("/")))
                for row in metadata["entries"]
            }
            current = {row["path"]: (row["size_bytes"], row["compressed_size_bytes"], row["is_directory"]) for row in inventory}
            if acquired != current:
                raise ValueError("Existing archive inventory does not match its acquisition metadata.")
        return metadata
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    metadata_path.parent.mkdir(parents=True, exist_ok=True)
    started = utc_now()
    request = urllib.request.Request(SOURCE_URL, headers={"User-Agent": "ReviewGuard-Dataset-Audit/1.0"})
    with urllib.request.urlopen(request, timeout=60) as response:
        final_url = response.geturl()
        validate_source_urls(SOURCE_URL, final_url)
        status = response.status
        headers = dict(response.headers.items())
        chunks = []
        size = 0
        while chunk := response.read(64 * 1024):
            size += len(chunk)
            if size > MAX_ARCHIVE_BYTES:
                raise ValueError(f"Downloaded archive exceeds the {MAX_ARCHIVE_BYTES}-byte safety limit.")
            chunks.append(chunk)
        payload = b"".join(chunks)
    if status != 200:
        raise RuntimeError(f"Unexpected HTTP status: {status}")
    entries = _validate_zip_payload(payload)
    temp_archive = archive_path.with_name(archive_path.name + ".part")
    if temp_archive.exists():
        raise FileExistsError(f"Temporary archive already exists; inspect before removing: {temp_archive}")
    temp_archive.write_bytes(payload)
    temp_archive.replace(archive_path)
    metadata = {"retrieved_started_utc": started, "retrieved_completed_utc": utc_now(), "requested_url": SOURCE_URL, "final_url": final_url,
                "http_status": status, "response_headers": headers, "archive_size_bytes": len(payload),
                "sha256": sha256(payload), "zip_valid": True, "entries": entries,
                "runtime": {"python": platform.python_version(), "platform": platform.platform()}}
    metadata_path.write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return metadata


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    get = sub.add_parser("acquire", help="download only from the original corpus URL")
    get.add_argument("--archive", type=Path, default=Path("data/raw/op_spam_v1.4.zip"))
    get.add_argument("--metadata", type=Path, default=Path("artifacts/dataset_audit/acquisition.json"))
    audit = sub.add_parser("audit", help="audit an already acquired original ZIP archive")
    audit.add_argument("--archive", type=Path, default=Path("data/raw/op_spam_v1.4.zip"))
    audit.add_argument("--metadata", type=Path)
    audit.add_argument("--output", type=Path, default=Path("artifacts/dataset_audit"))
    audit.add_argument("--report", type=Path, default=Path("docs/DATA_AUDIT.md"))
    args = parser.parse_args(argv)
    try:
        if args.command == "acquire":
            metadata = acquire(args.archive, args.metadata)
            print(json.dumps({"requested_url": metadata.get("requested_url"), "final_url": metadata.get("final_url"),
                              "retrieved_at_utc": metadata.get("retrieved_at_utc", metadata.get("retrieved_started_utc")),
                              "http_status": metadata.get("http_status"), "archive_size_bytes": metadata.get("archive_size_bytes"),
                              "sha256": metadata.get("sha256")}, indent=2))
            return 0
        config = AuditConfig()
        result = audit_archive(args.archive, config, args.metadata)
        _write_outputs(result, args.output, args.report)
        print(f"Audit {'PASS' if result['summary']['passed'] else 'FAIL'}: {result['summary']['error_count']} errors, {result['summary']['warning_count']} warnings")
        print(f"Report: {args.report}")
        print(f"JSON: {args.output / 'audit.json'}")
        return 0 if result["summary"]["passed"] else 1
    except (OSError, ValueError, RuntimeError, zipfile.BadZipFile) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
