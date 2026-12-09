# CIFAR-10 reproduction of He et al. (2016), Sec. 4.2

Protocol: 50k train / 10k test, SGD momentum 0.9, wd 1e-4, batch 128,
lr 0.1 divided by 10 at 32k and 48k, 64k iterations, pad-4 + flip.

| model | params (M) | paper err (%) | reproduced err (%) | delta |
|---|---:|---:|---:|---:|
| Plain-20 | 0.27 | - | 9.94 | - |
| Plain-56 | 0.85 | - | 15.04 | - |
| ResNet-20 | 0.27 | 8.75 | 8.41 | -0.34 |
| ResNet-32 | 0.46 | 7.51 | 8.17 | +0.66 |
| ResNet-56 | 0.85 | 6.97 | 7.31 | +0.34 |
