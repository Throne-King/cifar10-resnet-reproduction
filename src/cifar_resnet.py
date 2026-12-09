"""CIFAR-10 ResNet exactly as described in He et al., CVPR 2016 (Sec. 4.2).

Differences from the ImageNet ResNet-18 in ``models.py``:
  * 3x3 stem with 16 filters (no 7x7 conv, no max-pool);
  * three stages of ``n`` basic blocks with 16/32/64 filters;
  * depth = 6n + 2  ->  n=3/5/9/18 gives ResNet-20/32/56/110;
  * option A shortcut: identity with zero-padded channels and stride-2
    subsampling (the paper's choice for CIFAR-10).

``plain=True`` removes the shortcut entirely, giving the "plain network"
baseline used in Fig. 1 / Fig. 6 of the paper.
"""
from __future__ import annotations

import torch
import torch.nn as nn
import torch.nn.functional as F


class BasicBlock(nn.Module):
    expansion = 1

    def __init__(self, in_planes: int, planes: int, stride: int = 1,
                 option: str = "A", plain: bool = False):
        super().__init__()
        self.conv1 = nn.Conv2d(in_planes, planes, 3, stride=stride, padding=1, bias=False)
        self.bn1 = nn.BatchNorm2d(planes)
        self.conv2 = nn.Conv2d(planes, planes, 3, stride=1, padding=1, bias=False)
        self.bn2 = nn.BatchNorm2d(planes)
        self.plain = plain

        if plain:
            self.shortcut = None
        elif stride != 1 or in_planes != planes:
            if option == "A":
                pad = (planes - in_planes) // 2
                self.shortcut = _ZeroPadIdentity(stride, pad)
            elif option == "B":
                self.shortcut = nn.Sequential(
                    nn.Conv2d(in_planes, planes, 1, stride=stride, bias=False),
                    nn.BatchNorm2d(planes),
                )
            else:
                raise ValueError(f"unknown shortcut option: {option}")
        else:
            self.shortcut = nn.Identity()

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out = F.relu(self.bn1(self.conv1(x)), inplace=True)
        out = self.bn2(self.conv2(out))
        if not self.plain:
            out = out + self.shortcut(x)
        return F.relu(out, inplace=True)


class _ZeroPadIdentity(nn.Module):
    """Option A: subsample with stride 2, then pad extra channels with zeros."""

    def __init__(self, stride: int, pad: int):
        super().__init__()
        self.stride = stride
        self.pad = pad

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        if self.stride != 1:
            x = x[:, :, :: self.stride, :: self.stride]
        if self.pad > 0:
            x = F.pad(x, (0, 0, 0, 0, self.pad, self.pad))
        return x


class CIFARResNet(nn.Module):
    def __init__(self, n: int, num_classes: int = 10, option: str = "A",
                 plain: bool = False):
        super().__init__()
        self.in_planes = 16
        self.conv1 = nn.Conv2d(3, 16, 3, stride=1, padding=1, bias=False)
        self.bn1 = nn.BatchNorm2d(16)
        self.layer1 = self._make_layer(16, n, 1, option, plain)
        self.layer2 = self._make_layer(32, n, 2, option, plain)
        self.layer3 = self._make_layer(64, n, 2, option, plain)
        self.fc = nn.Linear(64, num_classes)
        self.apply(_weights_init)

    def _make_layer(self, planes: int, num_blocks: int, stride: int,
                    option: str, plain: bool) -> nn.Sequential:
        layers = []
        for s in [stride] + [1] * (num_blocks - 1):
            layers.append(BasicBlock(self.in_planes, planes, s, option, plain))
            self.in_planes = planes
        return nn.Sequential(*layers)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out = F.relu(self.bn1(self.conv1(x)), inplace=True)
        out = self.layer1(out)
        out = self.layer2(out)
        out = self.layer3(out)
        out = F.adaptive_avg_pool2d(out, 1)
        out = torch.flatten(out, 1)
        return self.fc(out)


def _weights_init(m: nn.Module) -> None:
    if isinstance(m, (nn.Conv2d, nn.Linear)):
        nn.init.kaiming_normal_(m.weight, mode="fan_out", nonlinearity="relu")
        if getattr(m, "bias", None) is not None:
            nn.init.zeros_(m.bias)


def build_cifar_resnet(depth: int, num_classes: int = 10, option: str = "A",
                       plain: bool = False) -> CIFARResNet:
    n, rem = divmod(depth - 2, 6)
    if rem != 0 or n < 1:
        raise ValueError(f"depth must be 6n+2, got {depth}")
    return CIFARResNet(n, num_classes, option, plain)


def count_parameters(model: nn.Module) -> int:
    return sum(p.numel() for p in model.parameters() if p.requires_grad)


if __name__ == "__main__":
    for d in (20, 32, 56, 110):
        for plain in (False, True):
            net = build_cifar_resnet(d, plain=plain)
            x = torch.randn(2, 3, 32, 32)
            print(f"depth={d:3d} plain={plain} params={count_parameters(net)/1e6:.3f}M out={tuple(net(x).shape)}")
