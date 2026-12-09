from pathlib import Path

import torch
from torchvision import datasets, transforms
from torch.utils.data import DataLoader, random_split

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)

# MNIST 官方统计的均值和标准差
mean, std = 0.1307, 0.3081

train_tf = transforms.Compose([
    transforms.ToTensor(),
    transforms.Normalize((mean,), (std,)),
])
test_tf = transforms.Compose([
    transforms.ToTensor(),
    transforms.Normalize((mean,), (std,)),
])

train_full = datasets.MNIST(DATA, train=True, download=True, transform=train_tf)
test_set = datasets.MNIST(DATA, train=False, download=True, transform=test_tf)

# 固定随机种子，保证每次划分一致
g = torch.Generator().manual_seed(42)
train_set, val_set = random_split(
    train_full,
    [55000, 5000],
    generator=g,
)

train_loader = DataLoader(
    train_set, batch_size=64, shuffle=True,
    num_workers=0, pin_memory=torch.cuda.is_available(),
)
val_loader = DataLoader(
    val_set, batch_size=64, shuffle=False,
    num_workers=0, pin_memory=torch.cuda.is_available(),
)
test_loader = DataLoader(
    test_set, batch_size=64, shuffle=False,
    num_workers=0, pin_memory=torch.cuda.is_available(),
)

print("训练集:", len(train_set))
print("验证集:", len(val_set))
print("测试集:", len(test_set))
print("训练 batch 数:", len(train_loader))

xb, yb = next(iter(train_loader))
print("图像 batch:", xb.shape)
print("标签 batch:", yb.shape)
print("归一化后均值:", float(xb.mean()))
print("归一化后标准差:", float(xb.std()))