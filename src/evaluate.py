"""Evaluate a trained checkpoint: metrics, calibration, latency and features."""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "libs"))

from data import build_gpu_transforms, load_arrays, load_meta, load_split  # noqa: E402
from models import build_model, count_parameters  # noqa: E402
from train import GPUBatchSource  # noqa: E402

from sklearn.metrics import (  # noqa: E402
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
    top_k_accuracy_score,
)


def expected_calibration_error(probs: np.ndarray, y: np.ndarray, n_bins: int = 15) -> float:
    conf = probs.max(axis=1)
    pred = probs.argmax(axis=1)
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.sum() == 0:
            continue
        acc = (pred[m] == y[m]).mean()
        ece += m.mean() * abs(acc - conf[m].mean())
    return float(ece)


@torch.no_grad()
def collect_outputs(model, source, device):
    model.eval()
    logits_all, feats_all, labels_all = [], [], []
    for x, y in source:
        with torch.autocast("cuda", dtype=torch.float16):
            logits = model(x)
            feats = model.forward_features(x)
        logits_all.append(logits.float().cpu())
        feats_all.append(feats.float().cpu())
        labels_all.append(y.cpu())
    return (torch.cat(logits_all).numpy(), torch.cat(feats_all).numpy(),
            torch.cat(labels_all).numpy())


@torch.no_grad()
def latency(model, device, batch_size: int = 1, iters: int = 100):
    model.eval()
    x = torch.randn(batch_size, 3, 32, 32, device=device)
    for _ in range(20):
        model(x)
    torch.cuda.synchronize()
    start = torch.cuda.Event(enable_timing=True)
    end = torch.cuda.Event(enable_timing=True)
    start.record()
    for _ in range(iters):
        model(x)
    end.record()
    torch.cuda.synchronize()
    ms = start.elapsed_time(end) / iters
    return {"batch_size": batch_size, "ms_per_batch": float(ms), "ms_per_image": float(ms / batch_size),
            "images_per_s": float(1000.0 * batch_size / ms)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="resnet18_strong")
    args = ap.parse_args()
    run_dir = ROOT / "outputs" / "runs" / args.run
    out = run_dir / "eval"
    out.mkdir(parents=True, exist_ok=True)

    device = torch.device("cuda")
    meta = load_meta()
    split = load_split()
    _, _, test_x, test_y = load_arrays()
    _, eval_tf = build_gpu_transforms("strong", meta["mean"], meta["std"])

    ckpt = torch.load(run_dir / "best.pt", map_location=device, weights_only=False)
    cfg = ckpt["config"]
    model = build_model(cfg["model"]).to(device)
    model.load_state_dict(ckpt["model"])

    test_src = GPUBatchSource(test_x, test_y, split["test"], eval_tf, device, 256, shuffle=False)
    logits, feats, y = collect_outputs(model, test_src, device)
    probs = torch.softmax(torch.from_numpy(logits), dim=1).numpy()
    pred = probs.argmax(axis=1)
    names = meta["classes_zh"]
    labels = list(range(10))

    acc = float((pred == y).mean())
    top3 = float(top_k_accuracy_score(y, probs, k=3, labels=labels))
    precision, recall, f1, support = precision_recall_fscore_support(
        y, pred, labels=labels, average=None, zero_division=0)
    p_macro, r_macro, f_macro, _ = precision_recall_fscore_support(
        y, pred, labels=labels, average="macro", zero_division=0)
    p_weight, r_weight, f_weight, _ = precision_recall_fscore_support(
        y, pred, labels=labels, average="weighted", zero_division=0)
    cm = confusion_matrix(y, pred, labels=labels)
    nll = float(-np.log(np.clip(probs[np.arange(len(y)), y], 1e-12, 1.0)).mean())
    brier = float(np.mean(np.sum((probs - np.eye(10)[y]) ** 2, axis=1)))
    ece = expected_calibration_error(probs, y)
    conf = probs.max(axis=1)
    correct = pred == y

    metrics = {
        "run": args.run,
        "checkpoint_epoch": int(ckpt["epoch"]),
        "val_acc_at_best": float(ckpt["val_acc"]),
        "test_acc": acc,
        "test_top3_acc": top3,
        "test_error": 1.0 - acc,
        "precision_macro": float(p_macro),
        "recall_macro": float(r_macro),
        "f1_macro": float(f_macro),
        "precision_weighted": float(p_weight),
        "recall_weighted": float(r_weight),
        "f1_weighted": float(f_weight),
        "nll": nll,
        "brier": brier,
        "ece_15bin": ece,
        "params": count_parameters(model),
        "model_size_mb": float(sum(p.numel() * p.element_size() for p in model.parameters()) / 1e6),
        "mean_confidence": float(conf.mean()),
        "mean_confidence_correct": float(conf[correct].mean()),
        "mean_confidence_wrong": float(conf[~correct].mean()),
        "latency": [latency(model, device, 1, 200), latency(model, device, 128, 50)],
        "per_class": [
            {"class": names[i], "class_en": meta["classes_en"][i], "precision": float(precision[i]),
             "recall": float(recall[i]), "f1": float(f1[i]), "support": int(support[i])}
            for i in range(10)
        ],
        "confusion_matrix": cm.tolist(),
        "classes_zh": names,
        "classes_en": meta["classes_en"],
        "config": cfg,
    }
    (out / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    np.savez_compressed(out / "test_outputs.npz", y_true=y, y_pred=pred, probs=probs.astype(np.float16),
                        features=feats.astype(np.float16), logits=logits.astype(np.float16))

    # Human-readable per-class table and confusion matrix.
    with (out / "per_class.csv").open("w", encoding="utf-8-sig") as f:
        f.write("class,class_en,precision,recall,f1,support\n")
        for r in metrics["per_class"]:
            f.write(f"{r['class']},{r['class_en']},{r['precision']:.4f},{r['recall']:.4f},"
                    f"{r['f1']:.4f},{r['support']}\n")
    np.savetxt(out / "confusion_matrix.csv", cm, fmt="%d", delimiter=",")

    print(json.dumps({k: metrics[k] for k in
                      ["run", "checkpoint_epoch", "test_acc", "test_top3_acc", "f1_macro",
                       "ece_15bin", "params", "model_size_mb", "latency"]}, ensure_ascii=False, indent=2))
    print("saved to", out)


if __name__ == "__main__":
    main()
