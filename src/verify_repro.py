"""Re-evaluate saved reproduction checkpoints from scratch.

Loads outputs/repro/<run>/final.pt, rebuilds the architecture from config.json
and recomputes test error / per-class accuracy on the 10k test set, so the
numbers in SUMMARY.md can be checked independently of the training log.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cifar_resnet import build_cifar_resnet  # noqa: E402

REPRO = ROOT / "outputs" / "repro"


@torch.no_grad()
def main() -> None:
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    arr = np.load(ROOT / "data" / "cifar10_uint8.npz")
    tx = torch.from_numpy(np.ascontiguousarray(arr["train_x"])).to(device).permute(0, 3, 1, 2)
    vx = torch.from_numpy(np.ascontiguousarray(arr["test_x"])).to(device).permute(0, 3, 1, 2)
    vy = torch.from_numpy(arr["test_y"].astype(np.int64)).to(device)
    mean_img = tx.float().mean(dim=0) / 255.0

    rows = []
    for run in sorted(p for p in REPRO.iterdir() if (p / "config.json").exists()):
        cfg = json.loads((run / "config.json").read_text(encoding="utf-8"))
        if not (run / "final.pt").exists():
            continue
        net = build_cifar_resnet(cfg["depth"], option=cfg.get("option", "A"),
                                 plain=cfg.get("plain", False)).to(device)
        state = torch.load(run / "final.pt", map_location=device)
        net.load_state_dict(state["model"])
        net.eval()

        correct = torch.zeros(10, dtype=torch.long, device=device)
        total = torch.zeros(10, dtype=torch.long, device=device)
        for i in range(0, len(vy), 1000):
            xb = vx[i:i + 1000].float() / 255.0 - mean_img
            pred = net(xb).argmax(1)
            yb = vy[i:i + 1000]
            for c in range(10):
                m = yb == c
                total[c] += m.sum()
                correct[c] += (pred[m] == c).sum()
        err = 100.0 * (1.0 - correct.sum().item() / total.sum().item())
        per_class = (100.0 * correct / total).cpu().tolist()
        rows.append((run.name, err, per_class))
        print(f"{run.name:10s} test_err={err:6.2f}%  "
              f"per-class acc min={min(per_class):.1f}% max={max(per_class):.1f}%")

    out = REPRO / "verify.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["run", "test_err"] + [f"acc_{c}" for c in range(10)])
        for name, err, pc in rows:
            w.writerow([name, f"{err:.2f}"] + [f"{a:.2f}" for a in pc])
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
