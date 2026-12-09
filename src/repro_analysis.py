"""Visual analysis of the reproduced CIFAR-10 models.

Generates the figures used in the report:
  fig_samples.png    one example per class
  fig_aug.png        per-sample augmentation demo
  fig_confusion.png  ResNet-56 confusion matrix
  fig_perclass.png   per-class precision / recall / F1
  fig_tsne.png       t-SNE of ResNet-56 vs plain-56 features
  fig_errors.png     most confident mistakes of ResNet-56
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "libs"))

from cifar_resnet import build_cifar_resnet  # noqa: E402
from train_repro import augment_batch, to_float  # noqa: E402

FIG = ROOT / "outputs" / "repro" / "figs"
FIG.mkdir(parents=True, exist_ok=True)
REPRO = ROOT / "outputs" / "repro"
CLASSES = ["airplane", "automobile", "bird", "cat", "deer",
           "dog", "frog", "horse", "ship", "truck"]
CLASSES_ZH = ["飞机", "汽车", "鸟", "猫", "鹿", "狗", "青蛙", "马", "船", "卡车"]

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")


def load_data():
    arr = np.load(ROOT / "data" / "cifar10_uint8.npz")
    tx = torch.from_numpy(arr["train_x"]).to(device).permute(0, 3, 1, 2).contiguous()
    ty = torch.from_numpy(arr["train_y"].astype(np.int64)).to(device)
    vx = torch.from_numpy(arr["test_x"]).to(device).permute(0, 3, 1, 2).contiguous()
    vy = torch.from_numpy(arr["test_y"].astype(np.int64)).to(device)
    mean_img = tx.float().mean(dim=0) / 255.0
    return tx, ty, vx, vy, mean_img


def load_model(name: str):
    cfg = json.loads((REPRO / name / "config.json").read_text(encoding="utf-8"))
    net = build_cifar_resnet(cfg["depth"], option=cfg.get("option", "A"),
                             plain=cfg.get("plain", False)).to(device)
    net.load_state_dict(torch.load(REPRO / name / "final.pt", map_location=device)["model"])
    net.eval()
    return net


@torch.no_grad()
def predict(net, x_uint8, mean_img, batch=1000):
    probs, feats = [], []
    for i in range(0, len(x_uint8), batch):
        xb = to_float(x_uint8[i:i + batch], mean_img)
        f = net.forward_features(xb) if hasattr(net, "forward_features") else None
        if f is None:
            h = F.relu(net.bn1(net.conv1(xb)))
            h = net.layer3(net.layer2(net.layer1(h)))
            f = torch.flatten(F.adaptive_avg_pool2d(h, 1), 1)
        logits = net.fc(f)
        probs.append(torch.softmax(logits, 1).cpu())
        feats.append(f.cpu())
    return torch.cat(probs), torch.cat(feats)


def fig_samples(vx):
    fig, axes = plt.subplots(2, 5, figsize=(11, 4.8))
    for c, ax in enumerate(axes.ravel()):
        idx = np.where(torch.from_numpy(np.load(ROOT / "data" / "cifar10_uint8.npz")["test_y"]) == c)[0][0]
        ax.imshow(vx[idx].permute(1, 2, 0).cpu().numpy().astype(np.uint8))
        ax.set_title(f"{CLASSES[c]} / {CLASSES_ZH[c]}", fontsize=10)
        ax.axis("off")
    fig.suptitle("CIFAR-10 测试集每类一张示例（32×32）", fontsize=12)
    fig.tight_layout()
    fig.savefig(FIG / "fig_samples.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def fig_aug(tx):
    torch.manual_seed(7)
    img = tx[42:43].to(device)
    outs = [img]
    for _ in range(7):
        outs.append(augment_batch(to_float(img, torch.zeros(3, 32, 32, device=device))))
    fig, axes = plt.subplots(1, 8, figsize=(14, 2.3))
    for i, ax in enumerate(axes):
        if i == 0:
            ax.imshow(img[0].permute(1, 2, 0).cpu().numpy())
            ax.set_title("原始 32×32", fontsize=9)
        else:
            ax.imshow(outs[i][0].permute(1, 2, 0).cpu().numpy().clip(0, 1))
            ax.set_title(f"增强 #{i}", fontsize=9)
        ax.axis("off")
    fig.suptitle("逐样本增强：同一张图 7 次独立采样（补 4 像素 + 随机裁剪 + 随机翻转）", fontsize=11)
    fig.tight_layout()
    fig.savefig(FIG / "fig_aug.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def fig_confusion(vy, probs):
    pred = probs.argmax(1).numpy()
    y = vy.cpu().numpy()
    cm = np.zeros((10, 10), dtype=int)
    for t, p in zip(y, pred):
        cm[t, p] += 1

    fig, ax = plt.subplots(figsize=(7.6, 6.6))
    im = ax.imshow(cm, cmap="Blues")
    for i in range(10):
        for j in range(10):
            ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=8,
                    color="white" if cm[i, j] > cm.max() * 0.5 else "#333333")
    ax.set_xticks(range(10))
    ax.set_yticks(range(10))
    ax.set_xticklabels(CLASSES, rotation=45, ha="right", fontsize=9)
    ax.set_yticklabels(CLASSES, fontsize=9)
    ax.set_xlabel("预测类别")
    ax.set_ylabel("真实类别")
    ax.set_title("ResNet-56 在 CIFAR-10 测试集上的混淆矩阵（计数）")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    fig.savefig(FIG / "fig_confusion.png", dpi=200, bbox_inches="tight")
    plt.close(fig)

    prec, rec, f1 = [], [], []
    for c in range(10):
        tp = cm[c, c]
        p = tp / max(cm[:, c].sum(), 1)
        r = tp / max(cm[c, :].sum(), 1)
        prec.append(p); rec.append(r); f1.append(2 * p * r / max(p + r, 1e-9))
    return cm, np.array(prec), np.array(rec), np.array(f1)


def fig_perclass(prec, rec, f1):
    x = np.arange(10)
    w = 0.27
    fig, ax = plt.subplots(figsize=(11, 4.2))
    ax.bar(x - w, prec, w, label="Precision")
    ax.bar(x, rec, w, label="Recall")
    ax.bar(x + w, f1, w, label="F1")
    ax.set_xticks(x)
    ax.set_xticklabels([f"{c}\n{z}" for c, z in zip(CLASSES, CLASSES_ZH)], fontsize=8)
    ax.set_ylim(0.6, 1.02)
    ax.set_ylabel("score")
    ax.set_title("ResNet-56 逐类 Precision / Recall / F1")
    ax.grid(axis="y", alpha=0.3)
    ax.legend(ncol=3, fontsize=9)
    fig.tight_layout()
    fig.savefig(FIG / "fig_perclass.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def fig_tsne(feats_a, feats_b, y):
    from sklearn.manifold import TSNE
    n = 2000
    rng = np.random.default_rng(0)
    idx = rng.choice(len(y), n, replace=False)
    emb = {}
    for key, f in (("resnet", feats_a), ("plain", feats_b)):
        emb[key] = TSNE(n_components=2, perplexity=30, init="pca",
                        learning_rate="auto", random_state=0).fit_transform(f[idx].numpy())
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.2))
    for ax, key, title in ((axes[0], "resnet", "ResNet-56 特征"),
                           (axes[1], "plain", "Plain-56 特征")):
        sc = ax.scatter(emb[key][:, 0], emb[key][:, 1], c=y[idx], cmap="tab10", s=6, alpha=0.8)
        ax.set_title(title)
        ax.set_xticks([]); ax.set_yticks([])
    fig.colorbar(sc, ax=axes, ticks=range(10), fraction=0.025, pad=0.02)
    fig.suptitle("t-SNE：测试集 2000 个样本的 64 维全局平均池化特征", fontsize=12)
    fig.savefig(FIG / "fig_tsne.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def fig_errors(vx, vy, probs, k=12):
    conf, pred = probs.max(1)
    wrong = (pred != vy.cpu()).nonzero(as_tuple=True)[0]
    order = wrong[torch.argsort(conf[wrong], descending=True)][:k]
    fig, axes = plt.subplots(3, 4, figsize=(11, 7.6))
    for ax, i in zip(axes.ravel(), order):
        i = int(i)
        ax.imshow(vx[i].permute(1, 2, 0).cpu().numpy().astype(np.uint8))
        ax.set_title(f"真实 {CLASSES[vy[i]]}\n预测 {CLASSES[pred[i]]} ({conf[i]:.2f})", fontsize=9)
        ax.axis("off")
    fig.suptitle("ResNet-56 置信度最高的 12 个错误样本", fontsize=12)
    fig.tight_layout()
    fig.savefig(FIG / "fig_errors.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def main():
    tx, ty, vx, vy, mean_img = load_data()
    fig_samples(vx)
    fig_aug(tx)

    net = load_model("resnet56")
    probs, feats = predict(net, vx, mean_img)
    cm, prec, rec, f1 = fig_confusion(vy, probs)
    fig_perclass(prec, rec, f1)
    fig_errors(vx, vy, probs)

    plain = load_model("plain56")
    _, feats_plain = predict(plain, vx, mean_img)
    fig_tsne(feats, feats_plain, vy.cpu().numpy())

    metrics = {
        "test_err": float(100 * (1 - (probs.argmax(1) == vy.cpu()).float().mean())),
        "macro_f1": float(f1.mean()),
        "per_class": {c: {"precision": float(prec[i]), "recall": float(rec[i]),
                          "f1": float(f1[i])} for i, c in enumerate(CLASSES)},
        "confusion": cm.tolist(),
    }
    (REPRO / "analysis.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False),
                                         encoding="utf-8")
    print(json.dumps({k: v for k, v in metrics.items() if k != "confusion"}, indent=2))
    print("figures ->", FIG)


if __name__ == "__main__":
    main()
