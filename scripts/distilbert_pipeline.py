"""DistilBERT training and inference utilities for Milestone 03."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import platform
import random
import sys
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader, Dataset
from transformers import (AutoModelForSequenceClassification, AutoTokenizer,
                          get_linear_schedule_with_warmup)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from run_baselines import EXPECTED_SHA256, load_records, split_definitions, training_indices_after_duplicate_collapse

MODEL_ID = "distilbert/distilbert-base-uncased"
REVISION = "12040accade4e8a0f71eabdb258fecc2e7e948be"
LABELS = {"truthful": 0, "deceptive": 1}
SEED = 1729
ARTIFACTS = ROOT / "artifacts"
OUTPUT = ARTIFACTS / "experiments/distilbert"
MODEL_CACHE = ARTIFACTS / "models/distilbert"


def seed_everything(seed: int = SEED) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.use_deterministic_algorithms(True, warn_only=True)
    if hasattr(torch.backends, "cudnn"):
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False


def make_splits(records: list[dict], output: Path, seed: int = SEED) -> dict:
    """Reuse saved test boundaries; select 4/16 training hotels per validation fold."""
    base = {r["review_id"]: r for r in records}
    exact_ids = {}
    for row in records:
        exact_ids.setdefault(row["text_sha256"], []).append(row["review_id"])
    rows, summaries = [], []
    for track, folds in split_definitions(records).items():
        for fold, train_idx, test_idx in folds:
            train = [records[i] for i in train_idx]
            test = [records[i] for i in test_idx]
            hotels = sorted({r["hotel"] for r in train})
            # Fixed seed-derived rotation retains four held-out hotels and subgroup coverage.
            offset = int(hashlib.sha256(f"{seed}:{track}:{fold}".encode()).hexdigest()[:8], 16) % len(hotels)
            val_hotels = set((hotels[offset:] + hotels[:offset])[:max(1, round(len(hotels) * .25))])
            train_rows = [r for r in train if r["hotel"] not in val_hotels]
            val_rows = [r for r in train if r["hotel"] in val_hotels]
            parts = {"train": train_rows, "validation": val_rows, "test": test}
            for part, part_rows in parts.items():
                for r in part_rows:
                    rows.append({"track": track, "fold": fold, "partition": part,
                                 "review_id": r["review_id"], "hotel": r["hotel"],
                                 "original_fold": r["original_fold"], "subgroup": r["subgroup"],
                                 "label": r["target"], "text_sha256": r["text_sha256"]})
            id_sets = [{r["review_id"] for r in part} for part in parts.values()]
            hotel_sets = [{r["hotel"] for r in part} for part in parts.values()]
            hash_sets = [{r["text_sha256"] for r in part} for part in parts.values()]
            for i in range(3):
                for j in range(i + 1, 3):
                    assert not id_sets[i] & id_sets[j]
                    assert not hotel_sets[i] & hotel_sets[j]
                    assert not hash_sets[i] & hash_sets[j]
            summaries.append({"track": track, "fold": fold,
                              **{k: len(v) for k, v in parts.items()},
                              "validation_hotels": sorted(val_hotels),
                              "test_review_ids_sha256": hashlib.sha256(
                                  "\n".join(sorted(r["review_id"] for r in test)).encode()).hexdigest()})
    output.mkdir(parents=True, exist_ok=True)
    with (output / "split_manifest.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    (output / "split_summary.json").write_text(json.dumps(summaries, indent=2), encoding="utf-8")
    return {"rows": len(rows), "splits": len(summaries), "summary": summaries}


class ReviewDataset(Dataset):
    def __init__(self, records: list[dict], tokenizer, max_length: int):
        self.records = records
        self.tokenizer = tokenizer
        self.max_length = max_length

    def __len__(self): return len(self.records)

    def __getitem__(self, index):
        row = self.records[index]
        text = row.get("text")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Review text must be a non-empty string")
        if row.get("target") not in (0, 1):
            raise ValueError("Target must be truthful=0 or deceptive=1")
        encoded = self.tokenizer(text, max_length=self.max_length, truncation=True,
                                 padding="max_length", return_attention_mask=True,
                                 return_tensors="pt")
        return {"input_ids": encoded["input_ids"].squeeze(0),
                "attention_mask": encoded["attention_mask"].squeeze(0),
                "labels": torch.tensor(row["target"], dtype=torch.long),
                "review_id": row["review_id"]}


def load_tokenizer(source: Path | None = None):
    if source is not None and (source / "tokenizer_config.json").exists():
        return AutoTokenizer.from_pretrained(str(source), local_files_only=True, use_fast=True)
    return AutoTokenizer.from_pretrained(MODEL_ID, revision=REVISION,
                                         cache_dir=str(MODEL_CACHE), use_fast=True)


def load_model(model_path: Path, device: str = "auto"):
    chosen = torch.device("cuda" if device == "auto" and torch.cuda.is_available()
                          else "cpu" if device == "auto" else device)
    model = AutoModelForSequenceClassification.from_pretrained(
        str(model_path), num_labels=2, id2label={0: "truthful", 1: "deceptive"},
        label2id={"truthful": 0, "deceptive": 1}, local_files_only=True)
    model.to(chosen).eval()
    return model, chosen


@torch.inference_mode()
def predict(text: str, model, tokenizer, device="cpu", max_length=256) -> dict:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Review text must be a non-empty string")
    batch = tokenizer(text, max_length=max_length, truncation=True,
                      padding=True, return_tensors="pt")
    batch = {key: value.to(device) for key, value in batch.items()}
    logits = model(**batch).logits[0].float()
    if logits.shape != (2,) or not torch.isfinite(logits).all():
        raise ValueError("Model returned invalid logits")
    scores = torch.softmax(logits, dim=-1)
    label = int(scores.argmax())
    return {"predicted_class": "deceptive" if label else "truthful",
            "label_id": label, "raw_logits": logits.cpu().tolist(),
            "softmax_scores": {"truthful": float(scores[0]), "deceptive": float(scores[1])},
            "calibrated_estimate": None,
            "score_note": "Uncalibrated corpus-model score; not a real-world fraud probability."}


def train(args):
    seed_everything(args.seed)
    records = load_records()
    splits_path = OUTPUT / "splits"
    make_splits(records, splits_path, args.seed)
    track_folds = split_definitions(records)[args.track]
    fold_entry = next((x for x in track_folds if x[0] == args.fold), None)
    if fold_entry is None: raise ValueError("Unknown track/fold")
    fold, tr_idx, te_idx = fold_entry
    full_train = [records[i] for i in tr_idx]
    available = sorted({r["hotel"] for r in full_train})
    offset = int(hashlib.sha256(f"{args.seed}:{args.track}:{fold}".encode()).hexdigest()[:8], 16) % len(available)
    val_hotels = set((available[offset:] + available[:offset])[:round(len(available)*.25)])
    train_rows = [r for r in full_train if r["hotel"] not in val_hotels]
    val_rows = [r for r in full_train if r["hotel"] in val_hotels]
    if args.smoke:
        train_rows = train_rows[:4]
        val_rows = val_rows[:4]
    if args.deduplicate_train:
        kept, _, _ = training_indices_after_duplicate_collapse(train_rows, np.arange(len(train_rows)))
        train_rows = [train_rows[i] for i in kept]
    tok = load_tokenizer()
    model = AutoModelForSequenceClassification.from_pretrained(
        MODEL_ID, revision=REVISION, cache_dir=str(MODEL_CACHE), num_labels=2,
        id2label={0:"truthful",1:"deceptive"}, label2id=LABELS)
    device = torch.device("cuda" if args.device == "auto" and torch.cuda.is_available() else "cpu" if args.device == "auto" else args.device)
    model.to(device)
    train_loader = DataLoader(ReviewDataset(train_rows,tok,args.max_length), batch_size=args.batch_size, shuffle=True)
    val_loader = DataLoader(ReviewDataset(val_rows,tok,args.max_length), batch_size=args.batch_size)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.learning_rate, weight_decay=args.weight_decay)
    total_steps = math.ceil(len(train_loader)/args.accumulation)*args.epochs
    scheduler = get_linear_schedule_with_warmup(optimizer, int(total_steps*args.warmup_ratio), total_steps)
    out = args.output_dir or (OUTPUT / "smoke" / args.track / fold if args.smoke else OUTPUT / "runs" / args.track / fold)
    out.mkdir(parents=True, exist_ok=True)
    best_loss = float("inf"); history=[]; global_step=0
    for epoch in range(args.epochs):
        model.train(); optimizer.zero_grad(set_to_none=True); train_loss=0.0
        for step,batch in enumerate(train_loader,1):
            batch={k:v.to(device) for k,v in batch.items() if k != "review_id"}
            loss=model(**batch).loss; (loss/args.accumulation).backward(); train_loss+=loss.item()
            if step%args.accumulation==0 or step==len(train_loader):
                optimizer.step(); scheduler.step(); optimizer.zero_grad(set_to_none=True); global_step+=1
        model.eval(); losses=[]
        with torch.no_grad():
            for batch in val_loader:
                batch={k:v.to(device) for k,v in batch.items() if k != "review_id"}
                losses.append(float(model(**batch).loss))
        val_loss=float(np.mean(losses)); history.append({"epoch":epoch+1,"train_loss":train_loss/len(train_loader),"validation_loss":val_loss})
        if val_loss<best_loss:
            best_loss=val_loss; model.save_pretrained(out / "best"); tok.save_pretrained(out / "best")
            torch.save({"optimizer":optimizer.state_dict(),"scheduler":scheduler.state_dict(),"epoch":epoch+1,"global_step":global_step},out/"resume_state.pt")
    (out/"history.json").write_text(json.dumps(history,indent=2),encoding="utf-8")
    metadata={"checkpoint":MODEL_ID,"revision":REVISION,"labels":LABELS,"seed":args.seed,
              "device":str(device),"max_length":args.max_length,"batch_size":args.batch_size,
              "gradient_accumulation":args.accumulation,"epochs":args.epochs,
              "learning_rate":args.learning_rate,"warmup_ratio":args.warmup_ratio,
              "weight_decay":args.weight_decay,"optimizer":"AdamW","scheduler":"linear",
              "software":{"python":sys.version,"torch":torch.__version__,"transformers":__import__('transformers').__version__,"numpy":np.__version__},
              "hardware":{"platform":platform.platform()},
              "best_validation_loss":best_loss,"dataset_sha256":EXPECTED_SHA256}
    (out/"config.json").write_text(json.dumps(metadata,indent=2),encoding="utf-8")
    return out


def main():
    p=argparse.ArgumentParser(); p.add_argument("--track",choices=["original_benchmark","hotel_group_kfold"],default="original_benchmark"); p.add_argument("--fold",default="fold1"); p.add_argument("--device",default="auto"); p.add_argument("--max-length",type=int,default=256); p.add_argument("--batch-size",type=int,default=2); p.add_argument("--accumulation",type=int,default=8); p.add_argument("--epochs",type=int,default=3); p.add_argument("--learning-rate",type=float,default=2e-5); p.add_argument("--weight-decay",type=float,default=.01); p.add_argument("--warmup-ratio",type=float,default=.1); p.add_argument("--seed",type=int,default=SEED); p.add_argument("--deduplicate-train",action="store_true"); p.add_argument("--smoke",action="store_true"); p.add_argument("--output-dir",type=Path)
    a=p.parse_args()
    if a.smoke: a.epochs=1; a.max_length=min(a.max_length,32); a.batch_size=2; a.accumulation=1
    print(train(a),flush=True)

if __name__=="__main__": main()
