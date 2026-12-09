"""Dataset and transform utilities for the CIFAR-10 small-data experiments."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from torch.utils.data import Dataset
from torchvision import transforms

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def load_meta():
    return json.loads((DATA / "meta.json").read_text(encoding="utf-8"))


def load_split():
    return json.loads((DATA / "split.json").read_text(encoding="utf-8"))


class CIFARSubset(Dataset):
    def __init__(self, images: np.ndarray, labels: np.ndarray, indices, transform=None):
        self.images = images
        self.labels = labels
        self.indices = np.asarray(indices, dtype=np.int64)
        self.transform = transform

    def __len__(self):
        return len(self.indices)

    def __getitem__(self, i):
        j = int(self.indices[i])
        img = Image.fromarray(self.images[j])
        if self.transform is not None:
            img = self.transform(img)
        return img, int(self.labels[j])


def build_transforms(aug: str, mean, std):
    normalize = transforms.Normalize(mean=mean, std=std)
    if aug == "none":
        train_tf = transforms.Compose([transforms.ToTensor(), normalize])
    elif aug == "basic":
        train_tf = transforms.Compose([
            transforms.RandomCrop(32, padding=4, padding_mode="reflect"),
            transforms.RandomHorizontalFlip(p=0.5),
            transforms.ToTensor(),
            normalize,
        ])
    elif aug == "strong":
        train_tf = transforms.Compose([
            transforms.RandomCrop(32, padding=4, padding_mode="reflect"),
            transforms.RandomHorizontalFlip(p=0.5),
            transforms.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.2),
            transforms.ToTensor(),
            normalize,
            transforms.RandomErasing(p=0.2, scale=(0.02, 0.15), ratio=(0.3, 3.3), value="random"),
        ])
    else:
        raise ValueError(f"unknown augmentation: {aug}")
    test_tf = transforms.Compose([transforms.ToTensor(), normalize])
    return train_tf, test_tf


def load_arrays():
    arr = np.load(DATA / "cifar10_uint8.npz")
    return arr["train_x"], arr["train_y"], arr["test_x"], arr["test_y"]


def build_gpu_transforms(aug: str, mean, std):
    """Batched GPU augmentation, equivalent in spirit to the PIL pipeline."""
    from torchvision.transforms import v2

    normalize = v2.Normalize(mean=mean, std=std)
    to_float = v2.ToDtype(torch.float32, scale=True)
    if aug == "none":
        train_tf = v2.Compose([to_float, normalize])
    elif aug == "basic":
        train_tf = v2.Compose([
            v2.RandomCrop(32, padding=4, padding_mode="reflect"),
            v2.RandomHorizontalFlip(p=0.5),
            to_float, normalize,
        ])
    elif aug == "strong":
        train_tf = v2.Compose([
            v2.RandomCrop(32, padding=4, padding_mode="reflect"),
            v2.RandomHorizontalFlip(p=0.5),
            v2.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.2),
            to_float, normalize,
            v2.RandomErasing(p=0.2, scale=(0.02, 0.15), ratio=(0.3, 3.3), value=0.0),
        ])
    else:
        raise ValueError(f"unknown augmentation: {aug}")
    eval_tf = v2.Compose([to_float, normalize])
    return train_tf, eval_tf


def build_datasets(aug: str = "strong"):
    meta = load_meta()
    split = load_split()
    arr = np.load(DATA / "cifar10_uint8.npz")
    train_x, train_y = arr["train_x"], arr["train_y"]
    test_x, test_y = arr["test_x"], arr["test_y"]
    train_tf, test_tf = build_transforms(aug, meta["mean"], meta["std"])
    train_ds = CIFARSubset(train_x, train_y, split["train"], train_tf)
    val_ds = CIFARSubset(train_x, train_y, split["val"], test_tf)
    test_ds = CIFARSubset(test_x, test_y, split["test"], test_tf)
    return train_ds, val_ds, test_ds, meta


def make_loader(ds, batch_size: int, shuffle: bool, workers: int = 4, seed: int = 0):
    g = torch.Generator()
    g.manual_seed(seed)
    return torch.utils.data.DataLoader(
        ds,
        batch_size=batch_size,
        shuffle=shuffle,
        num_workers=workers,
        pin_memory=True,
        persistent_workers=workers > 0,
        drop_last=shuffle,
        worker_init_fn=lambda _: np.random.seed(seed),
        generator=g,
    )
