"""Draw the ResNet-18-CIFAR architecture used in the report."""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "outputs" / "figures"
FONT = "C:/Windows/Fonts/simhei.ttf"
font_manager.fontManager.addfont(FONT)
plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False


def box(ax, x, y, w, h, title, sub="", fc="#EAF1FB", ec="#2F6DB3", fs=9):
    p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.012,rounding_size=0.018",
                       linewidth=1.2, edgecolor=ec, facecolor=fc)
    ax.add_patch(p)
    ax.text(x + w / 2, y + h * 0.62, title, ha="center", va="center", fontsize=fs, weight="bold", color="#17365D")
    if sub:
        ax.text(x + w / 2, y + h * 0.28, sub, ha="center", va="center", fontsize=7.3, color="#444444")


def arrow(ax, x1, y1, x2, y2, color="#555555"):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=10,
                                 linewidth=1.0, color=color, shrinkA=0, shrinkB=0))


def main():
    fig, ax = plt.subplots(figsize=(12.6, 5.5))
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")

    ax.text(0.5, 0.95, "ResNet-18-CIFAR 网络结构与残差连接", ha="center", va="center",
            fontsize=15, weight="bold", color="#17365D")
    y, h = 0.62, 0.18
    boxes = [
        (0.015, 0.115, "输入", "32×32×3", "#F2F2F2", "#666666"),
        (0.145, 0.115, "Stem", "3×3, 64 / BN / ReLU", "#EAF1FB", "#2F6DB3"),
        (0.275, 0.125, "Stage 1", "2×BasicBlock, 64\n32×32", "#EAF1FB", "#2F6DB3"),
        (0.415, 0.125, "Stage 2", "2×BasicBlock, 128\n16×16 (stride 2)", "#DCEAF7", "#2F6DB3"),
        (0.555, 0.125, "Stage 3", "2×BasicBlock, 256\n8×8 (stride 2)", "#CFE0F3", "#2F6DB3"),
        (0.695, 0.125, "Stage 4", "2×BasicBlock, 512\n4×4 (stride 2)", "#C2D7EF", "#2F6DB3"),
        (0.835, 0.085, "GAP", "4×4 → 512", "#EAF1FB", "#2F6DB3"),
        (0.930, 0.060, "FC", "10 类", "#FCE8D5", "#D95F02"),
    ]
    for x, w, t, s, fc, ec in boxes:
        box(ax, x, y, w, h, t, s, fc, ec)
    for i in range(len(boxes) - 1):
        x1 = boxes[i][0] + boxes[i][1]
        x2 = boxes[i + 1][0]
        arrow(ax, x1 + 0.002, y + h / 2, x2 - 0.002, y + h / 2)

    # Parameter / output annotations.
    ax.text(0.5, 0.50, "可训练参数：11,173,962（约 11.17 M）     全局平均池化后接 Dropout(0.2) 与线性分类器",
            ha="center", va="center", fontsize=8.8, color="#444444")

    # Residual block inset.
    ax.text(0.5, 0.39, "BasicBlock（实线为主路径，虚线为捷径）", ha="center", va="center",
            fontsize=11.5, weight="bold", color="#17365D")
    by, bh = 0.12, 0.17
    bx = [(0.12, 0.12, "输入 x", "H×W×C", "#F2F2F2", "#666666"),
          (0.30, 0.17, "3×3 Conv", "BN + ReLU", "#FCE8D5", "#D95F02"),
          (0.53, 0.17, "3×3 Conv", "BN", "#FCE8D5", "#D95F02"),
          (0.76, 0.10, "相加", "ReLU", "#E8F4EF", "#2A9D8F")]
    for x, w, t, s, fc, ec in bx:
        box(ax, x, by, w, bh, t, s, fc, ec, fs=8.8)
    for i in range(len(bx) - 1):
        x1 = bx[i][0] + bx[i][1]
        x2 = bx[i + 1][0]
        arrow(ax, x1 + 0.002, by + bh / 2, x2 - 0.002, by + bh / 2)
    # shortcut below
    ax.plot([0.18, 0.18, 0.76], [by - 0.01, 0.055, 0.055], color="#D95F02", lw=1.2, ls="--")
    arrow(ax, 0.76, 0.055, 0.785, by - 0.005, color="#D95F02")
    ax.text(0.47, 0.035, "捷径：恒等映射；尺寸变化时使用 1×1 Conv + BN", ha="center", va="center",
            fontsize=8, color="#D95F02")
    fig.savefig(FIG / "fig05_architecture.png", dpi=240, bbox_inches="tight")
    plt.close(fig)
    print("saved", FIG / "fig05_architecture.png")


if __name__ == "__main__":
    main()
