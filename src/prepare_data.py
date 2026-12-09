"""Prepare the CIFAR-10 small-data benchmark from Hugging Face parquet files.

Outputs
-------
data/cifar10_uint8.npz : all official train/test images and labels
data/split.json        : stratified 10k train / 2k val / 10k test indices
data/meta.json         : dataset statistics and class names
"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "libs"))

import numpy as np
import pyarrow.parquet as pq
from PIL import Image
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)

CLASSES_EN = ["airplane", "automobile", "bird", "cat", "deer",
              "dog", "frog", "horse", "ship", "truck"]
CLASSES_ZH = ["飞机", "汽车", "鸟", "猫", "鹿", "狗", "青蛙", "马", "船", "卡车"]


def decode_parquet(path: Path):
    table = pq.read_table(path, columns=["img", "label"])
    images = table.column("img").to_pylist()
    labels = np.asarray(table.column("label").to_pylist(), dtype=np.int64)
    arr = np.empty((len(images), 32, 32, 3), dtype=np.uint8)
    for i, rec in enumerate(images):
        arr[i] = np.asarray(Image.open(io.BytesIO(rec["bytes"])).convert("RGB"))
    return arr, labels


def main() -> None:
    train_x, train_y = decode_parquet(DATA / "cifar10_train.parquet")
    test_x, test_y = decode_parquet(DATA / "cifar10_test.parquet")
    assert train_x.shape == (50000, 32, 32, 3)
    assert test_x.shape == (10000, 32, 32, 3)

    rng = np.random.default_rng(20261128)
    train_idx, val_idx = [], []
    for c in range(10):
        idx = np.flatnonzero(train_y == c)
        rng.shuffle(idx)
        train_idx.extend(idx[:1000].tolist())
        val_idx.extend(idx[1000:1200].tolist())
    train_idx = np.asarray(sorted(train_idx), dtype=np.int64)
    val_idx = np.asarray(sorted(val_idx), dtype=np.int64)

    np.savez(DATA / "cifar10_uint8.npz",
             train_x=train_x, train_y=train_y,
             test_x=test_x, test_y=test_y)

    split = {
        "train": train_idx.tolist(),
        "val": val_idx.tolist(),
        "test": list(range(len(test_y))),
    }
    (DATA / "split.json").write_text(json.dumps(split), encoding="utf-8")

    tr_x = train_x[train_idx].astype(np.float32) / 255.0
    mean = tr_x.mean(axis=(0, 1, 2)).round(4).tolist()
    std = tr_x.std(axis=(0, 1, 2)).round(4).tolist()
    meta = {
        "name": "CIFAR-10",
        "classes_en": CLASSES_EN,
        "classes_zh": CLASSES_ZH,
        "image_shape": [32, 32, 3],
        "train_size": int(len(train_idx)),
        "val_size": int(len(val_idx)),
        "test_size": int(len(test_y)),
        "train_per_class": 1000,
        "val_per_class": 200,
        "test_per_class": 1000,
        "mean": mean,
        "std": std,
        "seed": 20261128,
        "source": "https://huggingface.co/datasets/uoft-cs/cifar10",
    }
    (DATA / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    print("saved", DATA / "cifar10_uint8.npz")
    print("train/val/test:", len(train_idx), len(val_idx), len(test_y))
    print("mean/std:", mean, std)
    for name, yy in [("train", train_y[train_idx]), ("val", train_y[val_idx]), ("test", test_y)]:
        print(name, np.bincount(yy, minlength=10).tolist())


if __name__ == "__main__":
    main()
