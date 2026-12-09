"""Exploratory data analysis figures for the CIFAR-10 small-data report."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch
from matplotlib import font_manager
from PIL import Image
from torchvision import transforms

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
DATA = ROOT / "data"
FIG = ROOT / "outputs" / "figures"
FIG.mkdir(parents=True, exist_ok=True)

FONT = "C:/Windows/Fonts/simhei.ttf"
FONT_BOLD = "C:/Windows/Fonts/msyhbd.ttc"
font_manager.fontManager.addfont(FONT)
font_manager.fontManager.addfont(FONT_BOLD)
plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.facecolor"] = "white"
plt.rcParams["savefig.facecolor"] = "white"
plt.rcParams["axes.edgecolor"] = "#555555"
plt.rcParams["axes.linewidth"] = 0.8
plt.rcParams["font.size"] = 10

C_MAIN = "#2F6DB3"
C_ACCENT = "#D95F02"
C_GREEN = "#2A9D8F"
C_GRAY = "#8A8A8A"


def load():
    meta = json.loads((DATA / "meta.json").read_text(encoding="utf-8"))
    split = json.loads((DATA / "split.json").read_text(encoding="utf-8"))
    arr = np.load(DATA / "cifar10_uint8.npz")
    return meta, split, arr


def fig_samples(meta, split, arr):
    tx, ty = arr["train_x"], arr["train_y"]
    idx = np.asarray(split["train"])
    rng = np.random.default_rng(7)
    fig, axes = plt.subplots(5, 10, figsize=(12.4, 7.2))
    for c in range(10):
        pool = idx[ty[idx] == c]
        chosen = rng.choice(pool, 5, replace=False)
        for r in range(5):
            ax = axes[r, c]
            ax.imshow(tx[chosen[r]])
            ax.set_xticks([]); ax.set_yticks([])
            for spine in ax.spines.values():
                spine.set_linewidth(0.6); spine.set_color("#BBBBBB")
            if r == 0:
                ax.set_title(f"{meta['classes_zh'][c]}\n{meta['classes_en'][c]}", fontsize=8.5, pad=4)
    fig.suptitle("CIFAR-10 小样本训练集图像样例（每类抽取 5 张）", fontsize=14, y=0.995)
    fig.subplots_adjust(left=0.02, right=0.99, top=0.91, bottom=0.02, wspace=0.08, hspace=0.06)
    fig.savefig(FIG / "fig01_samples.png", dpi=220, bbox_inches="tight")
    plt.close(fig)


def fig_distribution(meta, split, arr):
    ty = arr["train_y"]
    tr = np.bincount(ty[np.asarray(split["train"])], minlength=10)
    va = np.bincount(ty[np.asarray(split["val"])], minlength=10)
    te = np.bincount(arr["test_y"], minlength=10)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.1), gridspec_kw={"width_ratios": [1, 2.4]})
    labels = ["训练集", "验证集", "测试集"]
    values = [len(split["train"]), len(split["val"]), len(split["test"])]
    bars = ax1.bar(labels, values, color=[C_MAIN, C_GREEN, C_GRAY], width=0.55)
    for b, v in zip(bars, values):
        ax1.text(b.get_x() + b.get_width() / 2, v + 250, f"{v:,}", ha="center", va="bottom", fontsize=10)
    ax1.set_ylim(0, 12000)
    ax1.set_ylabel("图像数量 / 张")
    ax1.set_title("(a) 数据划分规模", fontsize=11)
    ax1.grid(axis="y", alpha=0.25, linestyle="--")
    ax1.spines[["top", "right"]].set_visible(False)

    x = np.arange(10)
    w = 0.26
    ax2.bar(x - w, tr, w, label="训练集", color=C_MAIN)
    ax2.bar(x, va, w, label="验证集", color=C_GREEN)
    ax2.bar(x + w, te, w, label="测试集", color=C_GRAY)
    ax2.set_xticks(x)
    ax2.set_xticklabels(meta["classes_zh"], fontsize=9)
    ax2.set_ylabel("图像数量 / 张")
    ax2.set_title("(b) 各类别样本分布", fontsize=11)
    ax2.legend(frameon=False, ncol=3, loc="upper center")
    ax2.set_ylim(0, 1250)
    ax2.grid(axis="y", alpha=0.25, linestyle="--")
    ax2.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIG / "fig02_distribution.png", dpi=220, bbox_inches="tight")
    plt.close(fig)


def fig_augmentation(meta, arr):
    torch.manual_seed(11)
    x = arr["train_x"][np.flatnonzero(arr["train_y"] == 6)[0]]
    img = Image.fromarray(x)
    aug = transforms.Compose([
        transforms.RandomCrop(32, padding=4, padding_mode="reflect"),
        transforms.RandomHorizontalFlip(p=0.5),
        transforms.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.2),
        transforms.ToTensor(),
        transforms.RandomErasing(p=1.0, scale=(0.02, 0.10), ratio=(0.3, 3.3), value=0),
    ])
    fig, axes = plt.subplots(1, 8, figsize=(13.6, 2.2))
    axes[0].imshow(img); axes[0].set_title("原图", fontsize=10)
    for i in range(1, 8):
        im = aug(img).permute(1, 2, 0).numpy()
        axes[i].imshow(np.clip(im, 0, 1))
        axes[i].set_title(f"增强 {i}", fontsize=10)
    for ax in axes:
        ax.set_xticks([]); ax.set_yticks([])
        for spine in ax.spines.values():
            spine.set_color("#CCCCCC")
    fig.suptitle("强增强策略示意（随机裁剪、水平翻转、颜色抖动、随机擦除）", fontsize=12, y=1.06)
    fig.tight_layout()
    fig.savefig(FIG / "fig03_augmentation.png", dpi=220, bbox_inches="tight")
    plt.close(fig)


def fig_class_mean(meta, split, arr):
    tx, ty = arr["train_x"], arr["train_y"]
    idx = np.asarray(split["train"])
    fig, axes = plt.subplots(2, 5, figsize=(10.5, 4.6))
    for c, ax in enumerate(axes.ravel()):
        pool = idx[ty[idx] == c]
        mean_img = tx[pool].astype(np.float32).mean(axis=0) / 255.0
        ax.imshow(mean_img)
        ax.set_title(f"{meta['classes_zh'][c]}（{meta['classes_en'][c]}）", fontsize=9)
        ax.set_xticks([]); ax.set_yticks([])
        for spine in ax.spines.values():
            spine.set_color("#BBBBBB")
    fig.suptitle("各类别训练图像的平均外观（类原型）", fontsize=13, y=1.00)
    fig.tight_layout()
    fig.savefig(FIG / "fig04_class_mean.png", dpi=220, bbox_inches="tight")
    plt.close(fig)


def main():
    meta, split, arr = load()
    fig_samples(meta, split, arr)
    fig_distribution(meta, split, arr)
    fig_augmentation(meta, arr)
    fig_class_mean(meta, split, arr)
    print("EDA figures saved to", FIG)


if __name__ == "__main__":
    main()
