from pathlib import Path
from collections import Counter

import torch
from torchvision import datasets, transforms
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
OUT = ROOT / "outputs"
DATA.mkdir(exist_ok=True)
OUT.mkdir(exist_ok=True)

# ToTensor: PIL 的 [0,255] uint8 -> [0,1] float，形状变为 (1,28,28)
tf = transforms.ToTensor()

train_set = datasets.MNIST(DATA, train=True, download=True, transform=tf)
test_set = datasets.MNIST(DATA, train=False, download=True, transform=tf)

print("训练集:", len(train_set))
print("测试集:", len(test_set))

x, y = train_set[0]
print("单张图像形状:", tuple(x.shape))
print("标签:", y)
print("像素范围:", float(x.min()), float(x.max()))

counts = Counter(train_set.targets.tolist())
print("每类数量:", [counts[i] for i in range(10)])

fig, axes = plt.subplots(2, 5, figsize=(10, 4.4))
for digit, ax in enumerate(axes.ravel()):
    idx = (train_set.targets == digit).nonzero(as_tuple=True)[0][0].item()
    img, label = train_set[idx]
    ax.imshow(img.squeeze(0), cmap="gray")
    ax.set_title(f"label = {label}")
    ax.axis("off")

fig.suptitle("MNIST：每个数字抽一张")
fig.tight_layout()
fig.savefig(OUT / "mnist_samples.png", dpi=200, bbox_inches="tight")
print("图片已保存:", OUT / "mnist_samples.png")