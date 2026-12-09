"""Generate result figures: curves, confusion matrix, t-SNE, Grad-CAM and errors."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch
import torch.nn.functional as F
from matplotlib import font_manager

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "libs"))

from sklearn.decomposition import PCA  # noqa: E402
from sklearn.manifold import TSNE  # noqa: E402
from sklearn.metrics import silhouette_score  # noqa: E402

FIG = ROOT / "outputs" / "figures"
RUNS = ROOT / "outputs" / "runs"

from data import load_arrays, load_meta  # noqa: E402
from models import build_model  # noqa: E402

FONT = "C:/Windows/Fonts/simhei.ttf"
FONT_BOLD = "C:/Windows/Fonts/msyhbd.ttc"
font_manager.fontManager.addfont(FONT)
font_manager.fontManager.addfont(FONT_BOLD)
plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.facecolor"] = "white"
plt.rcParams["savefig.facecolor"] = "white"
plt.rcParams["font.size"] = 9.5
plt.rcParams["axes.edgecolor"] = "#555555"
plt.rcParams["axes.linewidth"] = 0.8

COLORS = ["#2F6DB3", "#D95F02", "#2A9D8F", "#7B5AA6", "#E6AB02",
          "#C0392B", "#1B9E77", "#666666", "#E7298A", "#66A61E"]


def load_eval(run):
    out = RUNS / run / "eval"
    metrics = json.loads((out / "metrics.json").read_text(encoding="utf-8"))
    data = np.load(out / "test_outputs.npz")
    return metrics, data


def moving_average(x, k=5):
    x = np.asarray(x, dtype=float)
    if len(x) < k:
        return x
    pad = k // 2
    xp = np.pad(x, (pad, pad), mode="edge")
    return np.convolve(xp, np.ones(k) / k, mode="valid")


def fig_curves():
    histories = {}
    for run in ["simplecnn_strong", "resnet18_basic", "resnet18_strong_nols", "resnet18_strong"]:
        p = RUNS / run / "history.csv"
        if p.exists():
            histories[run] = np.genfromtxt(p, delimiter=",", names=True)
    if not histories:
        return
    labels = {
        "simplecnn_strong": "SimpleCNN + 强增强",
        "resnet18_basic": "ResNet-18 + 基础增强",
        "resnet18_strong_nols": "ResNet-18 + 强增强（无标签平滑）",
        "resnet18_strong": "ResNet-18 + 强增强 + 标签平滑（本文）",
    }
    palette = {
        "simplecnn_strong": "#2A9D8F",
        "resnet18_basic": "#8A8A8A",
        "resnet18_strong_nols": "#D95F02",
        "resnet18_strong": "#2F6DB3",
    }
    order = [k for k in ["simplecnn_strong", "resnet18_basic", "resnet18_strong_nols", "resnet18_strong"] if k in histories]
    fig, axes = plt.subplots(1, 3, figsize=(14.2, 4.1))
    for run in order:
        h = histories[run]
        ep = h["epoch"]
        lw = 2.4 if run == "resnet18_strong" else 1.5
        z = 5 if run == "resnet18_strong" else 2
        axes[0].plot(ep, h["train_loss"], color=palette[run], lw=0.7, alpha=0.18, zorder=1)
        axes[0].plot(ep, moving_average(h["train_loss"]), color=palette[run], lw=lw, label=labels[run], zorder=z)
        axes[1].plot(ep, h["val_loss"], color=palette[run], lw=0.7, alpha=0.18, zorder=1)
        axes[1].plot(ep, moving_average(h["val_loss"]), color=palette[run], lw=lw, zorder=z)
        axes[2].plot(ep, h["val_acc"] * 100, color=palette[run], lw=lw, zorder=z)
    axes[0].set_title("(a) 训练损失（标签平滑交叉熵）", fontsize=11)
    axes[1].set_title("(b) 验证损失（标准交叉熵）", fontsize=11)
    axes[2].set_title("(c) 验证集 Top-1 准确率", fontsize=11)
    for ax in axes:
        ax.set_xlabel("训练轮次 (epoch)")
        ax.grid(alpha=0.22, linestyle="--")
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("损失")
    axes[1].set_ylabel("损失")
    axes[2].set_ylabel("准确率 / %")
    axes[2].set_ylim(0, 100)
    fig.legend(loc="lower center", ncol=2, frameon=False, bbox_to_anchor=(0.5, -0.08), fontsize=8.8)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(FIG / "fig06_training_curves.png", dpi=230, bbox_inches="tight")
    plt.close(fig)


def fig_confusion(run, meta):
    metrics, data = load_eval(run)
    cm = np.asarray(metrics["confusion_matrix"], float)
    cmn = cm / cm.sum(axis=1, keepdims=True)
    fig, ax = plt.subplots(figsize=(8.4, 7.2))
    im = ax.imshow(cmn, cmap="Blues", vmin=0, vmax=1)
    names = meta["classes_zh"]
    ax.set_xticks(range(10)); ax.set_yticks(range(10))
    ax.set_xticklabels(names, rotation=35, ha="right")
    ax.set_yticklabels(names)
    ax.set_xlabel("预测类别"); ax.set_ylabel("真实类别")
    for i in range(10):
        for j in range(10):
            v = cmn[i, j]
            if v >= 0.005:
                ax.text(j, i, f"{v * 100:.0f}", ha="center", va="center", fontsize=7.6,
                        color="white" if v > 0.55 else "#222222")
    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.035)
    cbar.set_label("按真实类别归一化的比例")
    ax.set_title("ResNet-18 小样本模型在 CIFAR-10 测试集上的归一化混淆矩阵（%）", fontsize=11.5, pad=10)
    fig.tight_layout()
    fig.savefig(FIG / "fig07_confusion_matrix.png", dpi=240, bbox_inches="tight")
    plt.close(fig)


def fig_per_class(run, meta):
    metrics, _ = load_eval(run)
    rows = metrics["per_class"]
    names = [r["class"] for r in rows]
    p = [r["precision"] for r in rows]
    r = [r["recall"] for r in rows]
    f = [r["f1"] for r in rows]
    x = np.arange(10); w = 0.26
    fig, ax = plt.subplots(figsize=(10.4, 4.4))
    ax.bar(x - w, np.array(p) * 100, w, label="精确率", color="#2F6DB3")
    ax.bar(x, np.array(r) * 100, w, label="召回率", color="#2A9D8F")
    ax.bar(x + w, np.array(f) * 100, w, label="F1 分数", color="#D95F02")
    ax.set_xticks(x); ax.set_xticklabels(names)
    ax.set_ylim(45, 100)
    ax.set_ylabel("指标值 / %")
    ax.set_title("各类别分类指标（ResNet-18 + 强增强 + 标签平滑）", fontsize=11.5)
    ax.grid(axis="y", alpha=0.22, linestyle="--")
    ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.16))
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIG / "fig08_per_class_metrics.png", dpi=230, bbox_inches="tight")
    plt.close(fig)


def fig_tsne(run, meta):
    metrics, data = load_eval(run)
    feats = data["features"].astype(np.float32)
    y = data["y_true"].astype(np.int64)
    rng = np.random.default_rng(42)
    idx = []
    for c in range(10):
        pool = np.flatnonzero(y == c)
        idx.extend(rng.choice(pool, 200, replace=False).tolist())
    idx = np.asarray(idx)
    x = feats[idx]
    x = PCA(n_components=50, random_state=42).fit_transform(x)
    z = TSNE(n_components=2, perplexity=30, learning_rate="auto", init="pca",
             max_iter=1200, random_state=42, metric="cosine").fit_transform(x)
    sil = silhouette_score(z, y[idx])
    fig, ax = plt.subplots(figsize=(8.8, 6.6))
    for c in range(10):
        m = y[idx] == c
        ax.scatter(z[m, 0], z[m, 1], s=9, alpha=0.78, color=COLORS[c], label=meta["classes_zh"][c],
                   linewidths=0)
    ax.set_xticks([]); ax.set_yticks([])
    ax.set_xlabel("t-SNE 维度 1"); ax.set_ylabel("t-SNE 维度 2")
    ax.set_title(f"测试集深层特征的 t-SNE 可视化（每类 200 张，轮廓系数 = {sil:.3f}）", fontsize=11.2)
    ax.legend(loc="center left", bbox_to_anchor=(1.01, 0.5), frameon=False, markerscale=1.8, ncol=1)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIG / "fig09_tsne.png", dpi=240, bbox_inches="tight")
    plt.close(fig)
    return sil


def grad_cam(model, x, layer, class_idx):
    acts, grads = [], []

    def fwd_hook(_m, _i, o):
        acts.append(o)

    def bwd_hook(_m, _gi, go):
        grads.append(go[0])

    h1 = layer.register_forward_hook(fwd_hook)
    h2 = layer.register_full_backward_hook(bwd_hook)
    try:
        model.zero_grad(set_to_none=True)
        logits = model(x)
        logits[0, class_idx].backward()
        act = acts[0][0]
        grad = grads[0][0]
        weights = grad.mean(dim=(1, 2), keepdim=True)
        cam = F.relu((weights * act).sum(dim=0, keepdim=True))
        cam = F.interpolate(cam.unsqueeze(0), size=(32, 32), mode="bilinear", align_corners=False)[0, 0]
        cam = cam.detach().cpu().numpy()
        cam = (cam - cam.min()) / (cam.max() - cam.min() + 1e-8)
        return cam
    finally:
        h1.remove(); h2.remove()


def fig_gradcam(run, meta, raw_x):
    _, data = load_eval(run)
    y = data["y_true"]; pred = data["y_pred"]; probs = data["probs"].astype(np.float32)
    conf = probs.max(1)
    ckpt = torch.load(RUNS / run / "best.pt", map_location="cuda", weights_only=False)
    model = build_model(ckpt["config"]["model"]).cuda()
    model.load_state_dict(ckpt["model"]); model.eval()
    target_layer = model.layer4[-1].conv2
    mean = torch.tensor(meta["mean"], dtype=torch.float32, device="cuda").view(1, 3, 1, 1)
    std = torch.tensor(meta["std"], dtype=torch.float32, device="cuda").view(1, 3, 1, 1)

    correct = np.flatnonzero((pred == y) & (conf > 0.9))
    wrong = np.flatnonzero(pred != y)
    wrong = wrong[np.argsort(-conf[wrong])]
    picks = []
    for c in [8, 0, 6, 1]:
        cand = correct[(y[correct] == c)]
        if len(cand):
            picks.append(int(cand[0]))
    for c in [3, 5, 2, 9]:
        cand = wrong[(y[wrong] == c)]
        if len(cand):
            picks.append(int(cand[0]))
    picks = picks[:8]
    fig, axes = plt.subplots(2, 4, figsize=(12.2, 5.4))
    for k, idx in enumerate(picks):
        img = raw_x[idx].astype(np.float32) / 255.0
        x = torch.from_numpy(img).permute(2, 0, 1).unsqueeze(0).float().cuda()
        x = (x - mean) / std
        cam = grad_cam(model, x, target_layer, int(pred[idx]))
        ax = axes[k // 4, k % 4]
        ax.imshow(img)
        ax.imshow(cam, cmap="jet", alpha=0.48)
        ax.set_xticks([]); ax.set_yticks([])
        outcome = "正确" if pred[idx] == y[idx] else "错误"
        ax.set_title(f"{meta['classes_zh'][y[idx]]} → {meta['classes_zh'][pred[idx]]}\n"
                     f"{outcome}，置信度 {conf[idx]:.2f}", fontsize=8.8)
        for s in ax.spines.values():
            s.set_color("#CCCCCC")
    fig.suptitle("Grad-CAM 类激活图：上行正确分类，下行典型错误（红色为高响应区域）", fontsize=12.5, y=1.01)
    fig.tight_layout()
    fig.savefig(FIG / "fig10_gradcam.png", dpi=240, bbox_inches="tight")
    plt.close(fig)


def fig_confusion_errors(run, meta, raw_x):
    _, data = load_eval(run)
    y = data["y_true"]; pred = data["y_pred"]; probs = data["probs"].astype(np.float32)
    conf = probs.max(1)
    wrong = np.flatnonzero(pred != y)
    wrong = wrong[np.argsort(-conf[wrong])]
    picks, seen = [], set()
    for i in wrong:
        key = (int(y[i]), int(pred[i]))
        if key not in seen:
            seen.add(key); picks.append(int(i))
        if len(picks) == 12:
            break
    fig, axes = plt.subplots(3, 4, figsize=(10.8, 7.0))
    for ax, idx in zip(axes.ravel(), picks):
        ax.imshow(raw_x[idx])
        ax.set_xticks([]); ax.set_yticks([])
        ax.set_title(f"真实：{meta['classes_zh'][y[idx]]}    预测：{meta['classes_zh'][pred[idx]]}\n"
                     f"置信度 {conf[idx]:.2f}", fontsize=8.8, color="#8B1A1A")
        for s in ax.spines.values():
            s.set_color("#CCCCCC")
    fig.suptitle("测试集中置信度最高的 12 个错误样本（按真实-预测类别对去重）", fontsize=12.5, y=1.01)
    fig.tight_layout()
    fig.savefig(FIG / "fig11_misclassified.png", dpi=240, bbox_inches="tight")
    plt.close(fig)


def fig_calibration(run):
    metrics, data = load_eval(run)
    probs = data["probs"].astype(np.float32)
    y = data["y_true"].astype(np.int64)
    conf = probs.max(1); pred = probs.argmax(1)
    correct = pred == y
    bins = np.linspace(0, 1, 16)
    centers, accs, counts = [], [], []
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.sum() == 0:
            continue
        centers.append((lo + hi) / 2); accs.append((pred[m] == y[m]).mean()); counts.append(m.sum())
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.0), gridspec_kw={"width_ratios": [1.1, 1]})
    ax1.plot([0, 1], [0, 1], "--", color="#777777", lw=1, label="理想校准")
    ax1.bar(centers, accs, width=0.055, color="#2F6DB3", alpha=0.85, label="实际准确率")
    ax1.set_xlim(0, 1); ax1.set_ylim(0, 1)
    ax1.set_xlabel("预测置信度"); ax1.set_ylabel("经验准确率")
    ax1.set_title(f"(a) 可靠性图（ECE = {metrics['ece_15bin']:.3f}）", fontsize=10.8)
    ax1.legend(frameon=False, loc="upper left")
    ax1.grid(alpha=0.2, linestyle="--")
    ax1.spines[["top", "right"]].set_visible(False)

    ax2.hist(conf[correct], bins=25, alpha=0.62, color="#2A9D8F", label="正确分类", density=True)
    ax2.hist(conf[~correct], bins=25, alpha=0.62, color="#C0392B", label="错误分类", density=True)
    ax2.set_xlabel("预测置信度"); ax2.set_ylabel("概率密度")
    ax2.set_title("(b) 正确与错误样本的置信度分布", fontsize=10.8)
    ax2.legend(frameon=False)
    ax2.grid(alpha=0.2, linestyle="--")
    ax2.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIG / "fig12_calibration.png", dpi=230, bbox_inches="tight")
    plt.close(fig)


def fig_comparison(summaries):
    names = ["SimpleCNN\n强增强", "ResNet-18\n基础增强", "ResNet-18\n强增强", "ResNet-18 强增强\n+标签平滑"]
    keys = ["simplecnn_strong", "resnet18_basic", "resnet18_strong_nols", "resnet18_strong"]
    acc = [summaries[k]["test_acc"] * 100 for k in keys]
    f1 = [summaries[k]["f1_macro"] * 100 for k in keys]
    params = [summaries[k]["params"] / 1e6 for k in keys]
    x = np.arange(4); w = 0.36
    fig, ax = plt.subplots(figsize=(9.2, 4.5))
    b1 = ax.bar(x - w / 2, acc, w, color="#2F6DB3", label="测试准确率")
    b2 = ax.bar(x + w / 2, f1, w, color="#D95F02", label="宏平均 F1")
    for bars in (b1, b2):
        for b in bars:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.7, f"{b.get_height():.1f}",
                    ha="center", va="bottom", fontsize=8.2)
    ax.set_xticks(x); ax.set_xticklabels(names, fontsize=8.8)
    ax.set_ylim(50, 100)
    ax.set_ylabel("指标值 / %")
    ax.set_title("不同模型与训练策略的测试集表现对比", fontsize=11.5)
    ax.grid(axis="y", alpha=0.22, linestyle="--")
    ax.legend(frameon=False, ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.26))
    ax.spines[["top", "right"]].set_visible(False)
    fig.subplots_adjust(bottom=0.26)
    fig.tight_layout()
    fig.savefig(FIG / "fig13_model_comparison.png", dpi=230, bbox_inches="tight")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="resnet18_strong")
    args = ap.parse_args()
    FIG.mkdir(exist_ok=True)
    meta = load_meta()
    train_x, train_y, test_x, test_y = load_arrays()
    fig_curves()
    fig_confusion(args.run, meta)
    fig_per_class(args.run, meta)
    sil = fig_tsne(args.run, meta)
    fig_gradcam(args.run, meta, test_x)
    fig_confusion_errors(args.run, meta, test_x)
    fig_calibration(args.run)

    summaries = {}
    for run in ["simplecnn_strong", "resnet18_basic", "resnet18_strong_nols", "resnet18_strong"]:
        p = RUNS / run / "eval" / "metrics.json"
        if p.exists():
            summaries[run] = json.loads(p.read_text(encoding="utf-8"))
    if len(summaries) == 4:
        fig_comparison(summaries)
    print("figures generated; t-SNE silhouette =", sil)


if __name__ == "__main__":
    main()
