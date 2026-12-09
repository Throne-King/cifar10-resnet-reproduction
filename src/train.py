"""Train a CNN on the CIFAR-10 small-data split with AMP and cosine LR decay.

The 10k training images are kept on the GPU and augmented as whole batches,
which removes the CPU/PIL bottleneck on this small benchmark.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from torch.optim import SGD
from torch.optim.lr_scheduler import LambdaLR

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from data import build_gpu_transforms, load_arrays, load_meta, load_split  # noqa: E402
from models import build_model, count_parameters  # noqa: E402


def set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.benchmark = True


def topk_correct(logits: torch.Tensor, target: torch.Tensor, k: int = 1) -> int:
    _, pred = logits.topk(k, dim=1, largest=True, sorted=True)
    return int(pred.eq(target.view(-1, 1)).any(dim=1).sum().item())


def make_scheduler(optimizer, epochs: int, warmup: int) -> LambdaLR:
    def lr_lambda(epoch: int) -> float:
        if epoch < warmup:
            return float(epoch + 1) / max(1, warmup)
        progress = (epoch - warmup) / max(1, epochs - warmup)
        return 0.5 * (1.0 + math.cos(math.pi * progress))

    return LambdaLR(optimizer, lr_lambda)


class GPUBatchSource:
    """A deterministic indexable source that applies batched transforms on GPU."""

    def __init__(self, images, labels, indices, transform, device, batch_size=128,
                 shuffle=False, seed=2026, drop_last=False):
        self.x = torch.from_numpy(np.ascontiguousarray(images[indices])).to(device)
        self.x = self.x.permute(0, 3, 1, 2).contiguous()  # uint8 [N,3,32,32]
        self.y = torch.from_numpy(np.asarray(labels)[indices]).long().to(device)
        self.transform = transform
        self.device = device
        self.batch_size = batch_size
        self.shuffle = shuffle
        self.drop_last = drop_last
        self.seed = seed
        self.epoch = 0

    def __len__(self):
        n = len(self.y)
        return n // self.batch_size if self.drop_last else math.ceil(n / self.batch_size)

    def __iter__(self):
        n = len(self.y)
        if self.shuffle:
            g = torch.Generator(device=self.device)
            g.manual_seed(self.seed + self.epoch)
            self.epoch += 1
            order = torch.randperm(n, device=self.device, generator=g)
        else:
            order = torch.arange(n, device=self.device)
        for start in range(0, n, self.batch_size):
            idx = order[start:start + self.batch_size]
            if self.drop_last and len(idx) < self.batch_size:
                continue
            xb = self.x[idx]
            if self.transform is not None:
                xb = self.transform(xb)
            yield xb, self.y[idx]


@torch.no_grad()
def evaluate(model, source, criterion, device, amp: bool = True):
    model.eval()
    total_loss, total, top1, top3 = 0.0, 0, 0, 0
    for x, y in source:
        with torch.autocast("cuda", dtype=torch.float16, enabled=amp):
            logits = model(x)
            loss = criterion(logits, y)
        total_loss += float(loss) * y.size(0)
        total += y.size(0)
        top1 += topk_correct(logits.float(), y, 1)
        top3 += topk_correct(logits.float(), y, 3)
    return total_loss / total, top1 / total, top3 / total


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--model", default="resnet18", choices=["resnet18", "simplecnn"])
    p.add_argument("--run-name", default="resnet18_strong")
    p.add_argument("--aug", default="strong", choices=["none", "basic", "strong"])
    p.add_argument("--epochs", type=int, default=120)
    p.add_argument("--batch-size", type=int, default=128)
    p.add_argument("--lr", type=float, default=0.1)
    p.add_argument("--weight-decay", type=float, default=5e-4)
    p.add_argument("--label-smoothing", type=float, default=0.1)
    p.add_argument("--warmup", type=int, default=5)
    p.add_argument("--seed", type=int, default=2026)
    p.add_argument("--no-amp", action="store_true")
    return p.parse_args()


def main() -> None:
    args = parse_args()
    set_seed(args.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    amp = (device.type == "cuda") and (not args.no_amp)
    if device.type != "cuda":
        raise RuntimeError("This training script requires a CUDA device.")

    out_dir = ROOT / "outputs" / "runs" / args.run_name
    out_dir.mkdir(parents=True, exist_ok=True)

    meta = load_meta()
    split = load_split()
    train_x, train_y, test_x, test_y = load_arrays()
    train_tf, eval_tf = build_gpu_transforms(args.aug, meta["mean"], meta["std"])

    train_src = GPUBatchSource(train_x, train_y, split["train"], train_tf, device,
                               args.batch_size, shuffle=True, seed=args.seed, drop_last=True)
    val_src = GPUBatchSource(train_x, train_y, split["val"], eval_tf, device,
                             256, shuffle=False, seed=args.seed)
    test_src = GPUBatchSource(test_x, test_y, split["test"], eval_tf, device,
                              256, shuffle=False, seed=args.seed)

    model = build_model(args.model).to(device)
    n_params = count_parameters(model)
    criterion = nn.CrossEntropyLoss(label_smoothing=args.label_smoothing)
    val_criterion = nn.CrossEntropyLoss()
    optimizer = SGD(model.parameters(), lr=args.lr, momentum=0.9,
                    weight_decay=args.weight_decay, nesterov=True)
    scheduler = make_scheduler(optimizer, args.epochs, args.warmup)
    scaler = torch.amp.GradScaler("cuda", enabled=amp)

    config = vars(args) | {
        "device": str(device),
        "gpu": torch.cuda.get_device_name(0),
        "train_size": len(train_src.y),
        "val_size": len(val_src.y),
        "test_size": len(test_src.y),
        "params": n_params,
        "classes": meta["classes_en"],
        "classes_zh": meta["classes_zh"],
        "mean": meta["mean"],
        "std": meta["std"],
        "torch": torch.__version__,
        "data_pipeline": "gpu_batched",
    }
    (out_dir / "config.json").write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")

    history = []
    hist_path = out_dir / "history.csv"
    with hist_path.open("w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow(["epoch", "lr", "train_loss", "train_acc",
                                "val_loss", "val_acc", "val_top3", "epoch_time_s"])

    best_acc = -1.0
    best_epoch = 0
    started = time.time()
    print(f"[run] {args.run_name} model={args.model} params={n_params:,} device={config['gpu']}", flush=True)
    print(f"[data] train={len(train_src.y)} val={len(val_src.y)} test={len(test_src.y)} aug={args.aug}", flush=True)

    for epoch in range(args.epochs):
        t0 = time.time()
        model.train()
        loss_sum, seen, correct = 0.0, 0, 0
        for step, (x, y) in enumerate(train_src):
            optimizer.zero_grad(set_to_none=True)
            with torch.autocast("cuda", dtype=torch.float16, enabled=amp):
                logits = model(x)
                loss = criterion(logits, y)
            scaler.scale(loss).backward()
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(optimizer)
            scaler.update()

            loss_sum += float(loss.detach()) * y.size(0)
            seen += y.size(0)
            correct += topk_correct(logits.detach().float(), y, 1)
            if step % 40 == 0:
                print(f"  epoch {epoch + 1:03d}/{args.epochs} step {step:03d}/{len(train_src)} "
                      f"loss={loss_sum / seen:.4f} acc={correct / seen:.4f}", flush=True)

        scheduler.step()
        val_loss, val_acc, val_top3 = evaluate(model, val_src, val_criterion, device, amp)
        epoch_time = time.time() - t0
        row = [epoch + 1, optimizer.param_groups[0]["lr"], loss_sum / seen, correct / seen,
               val_loss, val_acc, val_top3, epoch_time]
        history.append(row)
        with hist_path.open("a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(row)

        if val_acc > best_acc:
            best_acc, best_epoch = val_acc, epoch + 1
            torch.save({
                "model": model.state_dict(),
                "epoch": epoch + 1,
                "val_acc": val_acc,
                "config": config,
                "classes": meta["classes_en"],
                "classes_zh": meta["classes_zh"],
            }, out_dir / "best.pt")
        print(f"[epoch {epoch + 1:03d}] train_loss={loss_sum / seen:.4f} train_acc={correct / seen:.4f} "
              f"val_loss={val_loss:.4f} val_acc={val_acc:.4f} lr={optimizer.param_groups[0]['lr']:.5f} "
              f"time={epoch_time:.1f}s best={best_acc:.4f}@{best_epoch}", flush=True)

    total_time = time.time() - started
    torch.save({
        "model": model.state_dict(), "epoch": args.epochs, "val_acc": val_acc,
        "config": config, "classes": meta["classes_en"], "classes_zh": meta["classes_zh"],
    }, out_dir / "last.pt")

    # Final test evaluation with the validation-selected checkpoint.
    ckpt = torch.load(out_dir / "best.pt", map_location=device, weights_only=False)
    model.load_state_dict(ckpt["model"])
    test_loss, test_acc, test_top3 = evaluate(model, test_src, val_criterion, device, amp)
    summary = {
        "run": args.run_name,
        "best_epoch": best_epoch,
        "best_val_acc": best_acc,
        "test_loss": test_loss,
        "test_acc": test_acc,
        "test_top3": test_top3,
        "total_train_time_s": total_time,
        "params": n_params,
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[done]", json.dumps(summary, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
