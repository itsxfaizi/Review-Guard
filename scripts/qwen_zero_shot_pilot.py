"""Local-only, fixed-prompt Qwen pilot against saved out-of-fold SVM predictions."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import time
from collections import defaultdict
from pathlib import Path

from run_baselines import ROOT, calculate_metrics, load_records

MODEL_ID = "Qwen/Qwen2.5-0.5B-Instruct"
REVISION = "eaa56b503cc0a8a4d15de1dd8bd2a7e95a716be2"
WEIGHTS_SHA256 = "fdf756fa7fcbe7404d5c60e26bff1a0c8b8aa1f72ced49e7dd0210fe288fb7fe"
PROMPT = (
    "Classify which benchmark label this hotel review most resembles. "
    "Truthful means written as a genuine review. Deceptive means intentionally fictional. "
    "This is a resemblance estimate, not proof of the author's intent. "
    "Reply with exactly one word: truthful or deceptive.\n\nReview:\n{review}"
)
BASELINE = ROOT / "artifacts/experiments/baselines/predictions.csv"
OUTPUT = ROOT / "artifacts/experiments/qwen/pilot.json"


def digest(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            sha.update(chunk)
    return sha.hexdigest()


def parse_label(response: str) -> int | None:
    label = response.strip().lower()
    if not re.fullmatch(r"(?:truthful|deceptive)[.!]?", label):
        return None
    return int(label.startswith("deceptive"))


def pilot_records(records: list[dict]) -> list[dict]:
    """One fixed, hash-selected review per hotel and subgroup (80 total)."""
    groups = defaultdict(list)
    for row in records:
        groups[(row["hotel"], row["subgroup"])].append(row)
    if len(groups) != 80:
        raise ValueError("Expected 20 hotels × four audited subgroups")
    return sorted(
        (min(rows, key=lambda row: hashlib.sha256(row["review_id"].encode()).hexdigest())
         for rows in groups.values()),
        key=lambda row: row["review_id"],
    )


def matched_svm(selected: list[dict], path: Path = BASELINE) -> dict[str, dict]:
    ids = {row["review_id"] for row in selected}
    with path.open(encoding="utf-8", newline="") as source:
        rows = [row for row in csv.DictReader(source)
                if row["track"] == "original_benchmark"
                and row["model"] == "linear_svm_char" and row["feature"] == "char"
                and row["review_id"] in ids]
    if len(rows) != len(ids) or {row["review_id"] for row in rows} != ids:
        raise ValueError("Saved SVM predictions do not exactly cover pilot IDs")
    by_id = {row["review_id"]: row for row in rows}
    if any(int(by_id[row["review_id"]]["true_label"]) != row["target"] for row in selected):
        raise ValueError("Saved SVM labels differ from audited source")
    return by_id


def run(model_dir: Path, output: Path = OUTPUT, limit: int = 80) -> dict:
    # Only a local directory is accepted; Transformers cannot fetch model files.
    weights = model_dir / "model.safetensors"
    if not model_dir.is_dir() or not weights.is_file():
        raise ValueError("Provide a complete local Qwen snapshot with model.safetensors")
    actual_sha = digest(weights)
    if actual_sha != WEIGHTS_SHA256:
        raise ValueError("Qwen weight digest differs from the pinned model")
    if not 1 <= limit <= 80:
        raise ValueError("limit must be between 1 and 80")
    selected = pilot_records(load_records())[:limit]
    svm = matched_svm(selected)

    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(model_dir, local_files_only=True, trust_remote_code=False)
    model = AutoModelForCausalLM.from_pretrained(
        model_dir, local_files_only=True, trust_remote_code=False, dtype=torch.float32,
    ).eval()
    results = []
    with torch.inference_mode():
        for row in selected:
            messages = [{"role": "user", "content": PROMPT.format(review=row["text"])}]
            rendered = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
            inputs = tokenizer(rendered, return_tensors="pt")
            if inputs["input_ids"].shape[1] > 2048:
                raise ValueError("Review exceeds frozen 2048-token input bound")
            start = time.perf_counter()
            generated = model.generate(**inputs, max_new_tokens=8, do_sample=False,
                                       pad_token_id=tokenizer.eos_token_id)
            elapsed = time.perf_counter() - start
            response = tokenizer.decode(generated[0, inputs["input_ids"].shape[1]:],
                                        skip_special_tokens=True)
            results.append({"review_id": row["review_id"], "hotel": row["hotel"],
                            "subgroup": row["subgroup"], "true_label": row["target"],
                            "predicted_label": parse_label(response),
                            "svm_label": int(svm[row["review_id"]]["predicted_label"]),
                            "input_tokens": int(inputs["input_ids"].shape[1]),
                            "latency_seconds": elapsed})

    valid = [row for row in results if row["predicted_label"] is not None]
    report = {"model": MODEL_ID, "revision": REVISION, "weights_sha256": actual_sha,
              "prompt_sha256": hashlib.sha256(PROMPT.encode()).hexdigest(),
              "method": "zero-shot greedy generation; no training or tuning",
              "selection": "one SHA-256-selected review per hotel and subgroup; sorted IDs; first limit",
              "n": len(results), "valid_output_count": len(valid),
              "accuracy_invalid_as_error": sum(r["predicted_label"] == r["true_label"]
                                               for r in results) / len(results),
              "qwen_valid_only": calculate_metrics(
                  [r["true_label"] for r in valid],
                  [r["predicted_label"] for r in valid]) if valid else None,
              "svm_same_ids": calculate_metrics(
                  [r["true_label"] for r in results],
                  [r["svm_label"] for r in results]),
              "predictions": results}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--limit", type=int, default=80)
    args = parser.parse_args()
    result = run(args.model_dir, args.output, args.limit)
    print(json.dumps({k: v for k, v in result.items() if k != "predictions"}))
