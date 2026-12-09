"""Plot the reproduction of He et al. (2016) CIFAR-10 experiments.

Produces:
  outputs/repro/fig_repro_curves.png   training loss + test error vs iteration
  outputs/repro/fig_repro_compare.png  final test error vs the paper's Table 6
  outputs/repro/SUMMARY.md             machine-readable comparison table
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
REPRO = ROOT / "outputs" / "repro"

PAPER = {"resnet20": 8.75, "resnet32": 7.51, "resnet56": 6.97}
LABEL = {"resnet20": "ResNet-20", "resnet32": "ResNet-32", "resnet56": "ResNet-56",
         "plain20": "Plain-20", "plain56": "Plain-56"}
COLOR = {"resnet20": "#2ca02c", "resnet32": "#d62728", "resnet56": "#9467bd",
         "plain20": "#1f77b4", "plain56": "#ff7f0e"}


def load_history(name: str):
    path = REPRO / name / "history.csv"
    if not path.exists():
        return None
    iters, loss, err = [], [], []
    with path.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            iters.append(int(row["iter"]))
            loss.append(float(row["train_loss"]))
            err.append(float(row["test_err"]))
    return iters, loss, err


def main() -> None:
    names = [n for n in ("plain20", "plain56", "resnet20", "resnet32", "resnet56")
             if (REPRO / n / "history.csv").exists()]
    done = [n for n in names if (REPRO / n / "summary.json").exists()]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2))
    for n in names:
        it, loss, err = load_history(n)
        axes[0].plot(it, loss, label=LABEL[n], color=COLOR[n], lw=1.4)
        axes[1].plot(it, err, label=LABEL[n], color=COLOR[n], lw=1.4)
    for ax in axes:
        for m in (32000, 48000):
            ax.axvline(m, color="gray", ls=":", lw=1)
        ax.set_xlabel("iteration")
        ax.grid(alpha=0.3)
    axes[0].set_ylabel("training loss")
    axes[1].set_ylabel("test error (%)")
    axes[0].set_title("Training loss (paper Fig. 6 left)")
    axes[1].set_title("Test error (paper Fig. 6 right)")
    axes[1].legend(fontsize=9)
    fig.tight_layout()
    fig.savefig(REPRO / "fig_repro_curves.png", dpi=200, bbox_inches="tight")

    # Final comparison with Table 6
    rows = []
    for n in done:
        s = json.loads((REPRO / n / "summary.json").read_text(encoding="utf-8"))
        rows.append((n, s["test_err"], s["params"]))
    res = [r for r in rows if r[0] in PAPER]
    if res:
        fig2, ax = plt.subplots(figsize=(6.4, 4.0))
        x = range(len(res))
        ours = [r[1] for r in res]
        paper = [PAPER[r[0]] for r in res]
        ax.bar([i - 0.2 for i in x], ours, width=0.4, label="this reproduction")
        ax.bar([i + 0.2 for i in x], paper, width=0.4, label="paper (Table 6)")
        ax.set_xticks(list(x))
        ax.set_xticklabels([LABEL[r[0]] for r in res])
        ax.set_ylabel("test error (%)")
        ax.set_title("CIFAR-10 test error: reproduction vs paper")
        ax.legend()
        for i, (o, p) in enumerate(zip(ours, paper)):
            ax.text(i - 0.2, o + 0.1, f"{o:.2f}", ha="center", fontsize=8)
            ax.text(i + 0.2, p + 0.1, f"{p:.2f}", ha="center", fontsize=8)
        fig2.tight_layout()
        fig2.savefig(REPRO / "fig_repro_compare.png", dpi=200, bbox_inches="tight")

    lines = ["# CIFAR-10 reproduction of He et al. (2016), Sec. 4.2", "",
             "Protocol: 50k train / 10k test, SGD momentum 0.9, wd 1e-4, batch 128,",
             "lr 0.1 divided by 10 at 32k and 48k, 64k iterations, pad-4 + flip.", "",
             "| model | params (M) | paper err (%) | reproduced err (%) | delta |",
             "|---|---:|---:|---:|---:|"]
    for n, err, params in rows:
        paper = PAPER.get(n)
        paper_s = f"{paper:.2f}" if paper is not None else "-"
        delta = f"{err - paper:+.2f}" if paper is not None else "-"
        lines.append(f"| {LABEL[n]} | {params/1e6:.2f} | {paper_s} | {err:.2f} | {delta} |")
    (REPRO / "SUMMARY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
