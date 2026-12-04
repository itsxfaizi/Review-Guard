# Qwen zero-shot feasibility pilot (2026-12-04)

## Decision being tested

Can an unmodified, independently licensed Qwen model classify ReviewGuard's audited hotel-review labels accurately enough for a free, noncommercial demo, and can it meet the existing hosting resource limits? This is an experiment only. The approved character SVM service and frontend are unchanged. A Qwen model fine-tuned on the Ott corpus would reintroduce the corpus-trained artifact rights question described in [rights review](RIGHTS_REVIEW.md).

## Frozen local protocol

- Candidate: official [Qwen2.5-0.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct), Apache 2.0; snapshot `eaa56b503cc0a8a4d15de1dd8bd2a7e95a716be2`; [model weight](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct/blob/eaa56b503cc0a8a4d15de1dd8bd2a7e95a716be2/model.safetensors) SHA-256 `fdf756fa7fcbe7404d5c60e26bff1a0c8b8aa1f72ced49e7dd0210fe288fb7fe`. Hugging Face lists the weight file at about 988 MB. Preserve the model licence and attribution if later redistributed. The pilot script verifies the weight digest but does not independently hash every tokenizer/config file; retain the complete immutable snapshot for the run.
- Runtime: existing local CPU PyTorch 2.15.0 and Transformers 5.24.1. Load only a user-supplied local model directory with `local_files_only=True` and `trust_remote_code=False`; no hosted inference or user review transfer. Float32, greedy decoding, eight new tokens maximum, and a fixed 2048-token input bound. Input above that bound fails rather than truncates silently.
- Input: the audited v1.4 ZIP, verified by the existing SHA-256 and audit check. Select one record per hotel and subgroup by lowest SHA-256 of its stable review ID: 20 hotels × four subgroups = 80 reviews. The selection is independent of labels and model outputs. The prompt is fixed in `scripts/qwen_zero_shot_pilot.py` before seeing any Qwen predictions. No examples, fine-tuning, calibration or threshold adjustment.
- Compare against saved character SVM out-of-fold predictions from the original benchmark track for exactly those 80 IDs. The script rejects missing/duplicate IDs and any label mismatch. It reports Qwen valid-output coverage, accuracy counting invalid responses as errors, valid-only classification metrics, the SVM metrics on the same IDs, input tokens and per-review latency. Valid-only Qwen metrics must always be read with the invalid count. Generated prose and self-reported confidence are not scores; the pilot does not claim ROC-AUC or probability calibration.
- Output: ignored `artifacts/experiments/qwen/pilot.json`, containing IDs, subgroup/hotel, labels, token counts, timings, prompt hash and model provenance. No original review text, full prompt or generated response is written. Use `--limit 8` only to check execution; its numbers are not a quality estimate. Do not revise the prompt against the 80 outputs and then claim a clean test on the same records.

## Host result (2026-12-04)

After explicit user approval, the pinned snapshot was downloaded into ignored `artifacts/models/qwen2.5-0.5b-instruct/`. Its 988,097,824-byte weight matched the SHA-256 above. No dependency was installed and no hosted inference was used. The eight-review smoke passed runtime/output parsing but contained only deceptive examples because `--limit 8` takes the first sorted IDs; it is not quality evidence.

The full 80-review run completed with 40 truthful and 40 deceptive source labels. All 80 Qwen outputs parsed as a single label. Independent recomputation from the saved ID-only artifact matched the script report:

| Metric, same 80 review IDs | Qwen zero-shot | Character SVM out-of-fold |
| --- | ---: | ---: |
| Accuracy | 0.4125 | 0.8875 |
| Deceptive precision | 0.4340 | 0.8974 |
| Deceptive recall | 0.5750 | 0.8750 |
| Deceptive F1 | 0.4946 | 0.8861 |
| Confusion, true rows × predicted columns, truthful/deceptive | `[[10, 30], [17, 23]]` | `[[36, 4], [5, 35]]` |

The host run took 2:13.87 wall time on four CPU threads. GNU time measured maximum process RSS of 3,413,428 KiB (~3.26 GiB). Per-review measured inference median/p95/max was 1.472/2.829/5.056 seconds; input lengths were 117–624 tokens. The saved artifact is ignored `artifacts/experiments/qwen/pilot.json` (26,438 bytes) and contains no raw review text, prompt or generated response. These are host measurements of the float32 experiment, not Render measurements. The official FP16 weight file alone is larger than Render Free's 512 MiB memory limit; this runtime does not fit the existing host candidate. Even the official [4-bit GPTQ variant](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GPTQ-Int4/tree/main) occupies about 471 MB of files before runtime memory, so it cannot be assumed to fit.

**Decision:** This fixed zero-shot candidate does not justify replacing the SVM. The sample is small and from one historical corpus, so it does not establish Qwen's quality on all reviews or other domains. Do not tune this prompt against these 80 outcomes and then report the same sample as an untouched test. Another model/prompt or quantized runtime would need a new frozen protocol, fresh held-out evaluation and separate resource measurements.

`AGENTS.md` requires explicit approval before downloading model weights or installing dependencies. The approved local run used:

```sh
.venv/bin/python scripts/qwen_zero_shot_pilot.py --model-dir /absolute/path/to/pinned/snapshot --limit 8
.venv/bin/python scripts/qwen_zero_shot_pilot.py --model-dir /absolute/path/to/pinned/snapshot
```

The eight-review smoke was inspected for runtime errors and invalid outputs only; the frozen prompt was not changed. Deployment/provider selection remains a separate gate.
