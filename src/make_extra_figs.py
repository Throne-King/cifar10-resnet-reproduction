"""Extra figures for the report: architecture, depth-error curve, ablation."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = Path(__file__).resolve().parents[1]
REPRO = ROOT / "outputs" / "repro"
OUT = REPRO / "figs"

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

BLUE = "#2F6DB3"
ORANGE = "#E07B39"
GRAY = "#8C8C8C"


def box(ax, x, y, w, h, text, fc="#EAF1FA", ec=BLUE, fs=10):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.06",
                                fc=fc, ec=ec, lw=1.2))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs)


def arrow(ax, p1, p2, color="#555555"):
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=12,
                                 lw=1.2, color=color))


def fig_arch():
    fig, ax = plt.subplots(figsize=(12.2, 3.4))
    ax.set_xlim(0, 12.4)
    ax.set_ylim(0, 3.6)
    ax.axis("off")

    ys, h = 1.35, 0.9
    xs = [0.15, 1.75, 3.35, 5.35, 7.35, 9.35, 10.75]
    labels = ["输入\n32×32×3", "Conv 3×3\n16, stride 1", "Stage 1\nn × Block, 16",
              "Stage 2\nn × Block, 32↓", "Stage 3\nn × Block, 64↓",
              "GAP\n64×1×1", "FC\n10"]
    widths = [1.3, 1.35, 1.75, 1.75, 1.75, 1.15, 0.95]
    for x, w, t in zip(xs, widths, labels):
        box(ax, x, ys, w, h, t, fs=9)
    for i in range(6):
        arrow(ax, (xs[i] + widths[i], ys + h / 2), (xs[i + 1], ys + h / 2))

    # block inset
    ax.add_patch(FancyBboxPatch((0.6, 0.06), 11.2, 0.78, boxstyle="round,pad=0.02,rounding_size=0.05",
                                fc="#FAFAFA", ec="#BBBBBB", lw=1, ls="--"))
    ax.text(0.8, 0.72, "BasicBlock：", fontsize=9, color="#444444")
    bx, by, bw, bh = 2.35, 0.22, 1.15, 0.42
    names = ["3×3 Conv", "BN + ReLU", "3×3 Conv", "BN", "⊕", "ReLU"]
    for i, t in enumerate(names):
        box(ax, bx + i * 1.45, by, bw, bh, t, fc="#F3F7FD", fs=8)
        if i < 5:
            arrow(ax, (bx + i * 1.45 + bw, by + bh / 2), (bx + (i + 1) * 1.45, by + bh / 2))
    # shortcut
    sx1, sy1 = bx - 0.35, by + bh / 2
    sx2 = bx + 4 * 1.45 + bw / 2
    ax.plot([sx1, sx1, sx2], [sy1, by + bh + 0.14, by + bh + 0.14], color=ORANGE, lw=1.3)
    arrow(ax, (sx2, by + bh + 0.14), (sx2, by + bh + 0.01), color=ORANGE)
    ax.text(sx2 - 1.15, by + bh + 0.2, "恒等捷径（跨 stage 时 stride 2 + 零填充）",
            fontsize=8, color=ORANGE)

    ax.set_title("CIFAR 版 ResNet 结构（深度 = 6n + 2，n=3/5/9 对应 20/32/56 层）", fontsize=11)
    fig.tight_layout()
    fig.savefig(OUT / "fig_arch.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def fig_depth():
    depth = [20, 32, 56]
    ours = [8.41, 8.17, 7.31]
    paper = [8.75, 7.51, 6.97]
    fig, ax = plt.subplots(figsize=(7.6, 4.4))
    ax.plot(depth, paper, "o-", color=ORANGE, label="论文 Table 6", lw=1.6, ms=7)
    ax.plot(depth, ours, "s-", color=BLUE, label="本次复现", lw=1.6, ms=7)
    ax.plot([20, 56], [9.94, 15.04], "d--", color=GRAY, label="plain（本次）", lw=1.4, ms=7)
    for d, v in zip(depth, ours):
        ax.annotate(f"{v:.2f}", (d, v), textcoords="offset points", xytext=(4, -14),
                    fontsize=8, color=BLUE)
    for d, v in zip(depth, paper):
        ax.annotate(f"{v:.2f}", (d, v), textcoords="offset points", xytext=(4, 8),
                    fontsize=8, color=ORANGE)
    for d, v in ((20, 9.94), (56, 15.04)):
        ax.annotate(f"{v:.2f}", (d, v), textcoords="offset points", xytext=(6, 2),
                    fontsize=8, color=GRAY)
    ax.set_xlabel("网络深度")
    ax.set_ylabel("测试误差 (%)")
    ax.set_xticks(depth)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=9)
    ax.set_title("深度与测试误差：ResNet 随深度下降，plain 网络反向恶化")
    fig.tight_layout()
    fig.savefig(OUT / "fig_depth.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def fig_ablation():
    names = ["ResNet-20", "ResNet-56", "Plain-56"]
    v1 = [8.66, 8.81, 16.99]
    v2 = [8.41, 7.31, 15.04]
    x = range(len(names))
    fig, ax = plt.subplots(figsize=(7.4, 4.2))
    b1 = ax.bar([i - 0.2 for i in x], v1, width=0.4, label="整批共享裁剪", color="#B9C6D6")
    b2 = ax.bar([i + 0.2 for i in x], v2, width=0.4, label="逐样本裁剪", color=BLUE)
    for bars in (b1, b2):
        for b in bars:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.15,
                    f"{b.get_height():.2f}", ha="center", fontsize=8)
    ax.set_xticks(list(x))
    ax.set_xticklabels(names)
    ax.set_ylabel("测试误差 (%)")
    ax.set_ylim(0, 18.5)
    ax.grid(axis="y", alpha=0.3)
    ax.legend(fontsize=9)
    ax.set_title("增强实现方式的影响：同一协议、同一种子")
    fig.tight_layout()
    fig.savefig(OUT / "fig_ablation.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    fig_arch()
    fig_depth()
    fig_ablation()
    print("saved to", OUT)
