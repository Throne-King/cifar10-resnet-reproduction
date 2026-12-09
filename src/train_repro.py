"""Reproduce the CIFAR-10 experiments of He et al. (CVPR 2016), Sec. 4.2.

Protocol from the paper:
  * 50k training images, 10k test images;
  * per-pixel mean subtracted, 4-pixel zero padding, random 32x32 crop,
    random horizontal flip (per image, independently);
  * SGD, momentum 0.9, weight decay 1e-4, batch size 128, LR 0.1;
  * LR divided by 10 at 32k and 48k iterations, 64k iterations total;
  * no dropout, BN after every conv, He initialization.

The whole training set stays on the GPU as float32; batches are augmented
per sample with vectorised gather/flip, so every image gets its own crop.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.optim import SGD

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cifar_resnet import build_cifar_resnet, count_parameters  # noqa: E402

DATA = ROOT / "data" / "cifar10_uint8.npz"


def set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.benchmark = False


def load_cifar(device: torch.device):
    arr = np.load(DATA)
    tx = torch.from_numpy(np.ascontiguousarray(arr["train_x"])).to(device).permute(0, 3, 1, 2).contiguous()
    ty = torch.from_numpy(arr["train_y"].astype(np.int64)).to(device)
    vx = torch.from_numpy(np.ascontiguousarray(arr["test_x"])).to(device).permute(0, 3, 1, 2).contiguous()
    vy = torch.from_numpy(arr["test_y"].astype(np.int64)).to(device)
    mean_img = tx.float().mean(dim=0) / 255.0   # per-pixel mean image
    return tx, ty, vx, vy, mean_img


def to_float(x_uint8: torch.Tensor, mean_img: torch.Tensor) -> torch.Tensor:
    return x_uint8.float().div_(255.0).sub_(mean_img.unsqueeze(0))


def augment_batch(xb: torch.Tensor, pad: int = 4) -> torch.Tensor:
    """Per-sample pad-4, random 32x32 crop and horizontal flip, vectorised.

    xb: [B, 3, 32, 32] float tensor on GPU (mean already subtracted).
    """
    b, c, h, w = xb.shape
    xp = F.pad(xb, (pad, pad, pad, pad))            # [B, C, H+2p, W+2p]
    oy = torch.randint(0, 2 * pad + 1, (b,), device=xb.device)
    ox = torch.randint(0, 2 * pad + 1, (b,), device=xb.device)
    r = torch.arange(h, device=xb.device)
    rows = oy[:, None] + r[None, :]                 # [B, H]
    cols = ox[:, None] + r[None, :]                 # [B, W]
    flat = xp[torch.arange(b, device=xb.device)[:, None, None, None],
              torch.arange(c, device=xb.device)[None, :, None, None],
              rows[:, None, :, None], cols[:, None, None, :]]
    flip = torch.rand(b, device=xb.device) < 0.5
    if bool(flip.any()):
        flat[flip] = flat[flip].flip(-1)
    return flat.contiguous()


@torch.no_grad()
def evaluate(model: nn.Module, x: torch.Tensor, y: torch.Tensor,
             mean_img: torch.Tensor, batch_size: int = 1000):
    model.eval()
    loss_sum, correct, total = 0.0, 0, 0
    for i in range(0, len(y), batch_size):
        logits = model(to_float(x[i:i + batch_size], mean_img))
        yb = y[i:i + batch_size]
        loss_sum += float(F.cross_entropy(logits, yb, reduction="sum"))
        correct += int((logits.argmax(1) == yb).sum())
        total += len(yb)
    model.train()
    return loss_sum / total, 100.0 * (1.0 - correct / total)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--depth", type=int, default=20)
    p.add_argument("--plain", action="store_true")
    p.add_argument("--option", default="A", choices=["A", "B"])
    p.add_argument("--iters", type=int, default=64000)
    p.add_argument("--batch-size", type=int, default=128)
    p.add_argument("--lr", type=float, default=0.1)
    p.add_argument("--momentum", type=float, default=0.9)
    p.add_argument("--weight-decay", type=float, default=1e-4)
    p.add_argument("--milestones", type=int, nargs="+", default=[32000, 48000])
    p.add_argument("--eval-every", type=int, default=500)
    p.add_argument("--no-mean-subtract", action="store_true")
    p.add_argument("--amp", action="store_true")
    p.add_argument("--seed", type=int, default=2026)
    p.add_argument("--out", required=True)
    p.add_argument("--resume", action="store_true")
    args = p.parse_args()

    set_seed(args.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    tx, ty, vx, vy, mean_img = load_cifar(device)
    if args.no_mean_subtract:
        mean_img = torch.zeros_like(mean_img)
    # keep uint8 on the GPU (150 MB) and convert each batch, so that several
    # training processes fit in 8 GB at the same time
    train_x, test_x = tx, vx

    model = build_cifar_resnet(args.depth, option=args.option, plain=args.plain).to(device)
    n_params = count_parameters(model)
    print(f"model depth={args.depth} plain={args.plain} option={args.option} "
          f"params={n_params/1e6:.3f}M", flush=True)

    opt = SGD(model.parameters(), lr=args.lr, momentum=args.momentum,
              weight_decay=args.weight_decay)
    scaler = torch.amp.GradScaler("cuda", enabled=args.amp)

    config = {
        "paper": "He et al., Deep Residual Learning for Image Recognition, CVPR 2016",
        "protocol": "Sec. 4.2 CIFAR-10",
        "depth": args.depth, "plain": args.plain, "option": args.option,
        "params": n_params, "iters": args.iters, "batch_size": args.batch_size,
        "lr": args.lr, "momentum": args.momentum, "weight_decay": args.weight_decay,
        "milestones": args.milestones, "mean_subtract": not args.no_mean_subtract,
        "augmentation": "per-sample pad4 + random crop + flip",
        "amp": args.amp, "seed": args.seed, "device": torch.cuda.get_device_name(0),
        "train_size": 50000, "test_size": 10000,
    }
    (out / "config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")

    hist_path = out / "history.csv"
    hist_file = open(hist_path, "a", newline="", encoding="utf-8")
    writer = csv.writer(hist_file)
    if hist_file.tell() == 0:
        writer.writerow(["iter", "epoch", "lr", "train_loss", "test_loss", "test_err"])

    start_iter = 0
    if args.resume and (out / "last.pt").exists():
        ckpt = torch.load(out / "last.pt", map_location=device)
        model.load_state_dict(ckpt["model"])
        opt.load_state_dict(ckpt["optimizer"])
        start_iter = ckpt["iter"]
        print(f"resumed from iter {start_iter}", flush=True)

    model.train()
    t0 = time.time()
    running_loss, running_n = 0.0, 0
    lr = args.lr
    perm = torch.randperm(train_x.shape[0], device=device)
    pos = 0
    for it in range(start_iter + 1, args.iters + 1):
        lr = args.lr * (0.1 ** sum(it > m for m in args.milestones))
        for g in opt.param_groups:
            g["lr"] = lr

        if pos + args.batch_size > train_x.shape[0]:
            perm = torch.randperm(train_x.shape[0], device=device)
            pos = 0
        idx = perm[pos:pos + args.batch_size]
        pos += args.batch_size
        xb = augment_batch(to_float(train_x[idx], mean_img))
        yb = ty[idx]

        opt.zero_grad(set_to_none=True)
        with torch.amp.autocast("cuda", enabled=args.amp):
            logits = model(xb)
            loss = F.cross_entropy(logits, yb)
        scaler.scale(loss).backward()
        scaler.step(opt)
        scaler.update()

        running_loss += float(loss.detach())
        running_n += 1

        if it % args.eval_every == 0:
            torch.save({"model": model.state_dict(), "optimizer": opt.state_dict(),
                        "iter": it}, out / "last.pt")

        if it % args.eval_every == 0 or it == args.iters:
            test_loss, test_err = evaluate(model, test_x, vy, mean_img)
            train_loss = running_loss / running_n
            running_loss, running_n = 0.0, 0
            epoch = it * args.batch_size / 50000
            writer.writerow([it, f"{epoch:.2f}", f"{lr:.6f}", f"{train_loss:.4f}",
                             f"{test_loss:.4f}", f"{test_err:.2f}"])
            hist_file.flush()
            elapsed = time.time() - t0
            print(f"iter {it:6d} epoch {epoch:6.1f} lr {lr:.4f} "
                  f"train_loss {train_loss:.4f} test_err {test_err:.2f}% "
                  f"({elapsed/60:.1f} min)", flush=True)

    torch.save({"model": model.state_dict(), "iter": args.iters}, out / "final.pt")
    test_loss, test_err = evaluate(model, test_x, vy, mean_img)
    summary = {"test_err": test_err, "test_loss": test_loss,
               "params": n_params, "elapsed_min": (time.time() - t0) / 60}
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"FINAL test_err={test_err:.2f}% test_loss={test_loss:.4f}", flush=True)
    hist_file.close()


if __name__ == "__main__":
    main()
