# 复现 He et al. (2016) 的 CIFAR-10 实验

> 论文：Kaiming He, Xiangyu Zhang, Shaoqing Ren, Jian Sun.
> *Deep Residual Learning for Image Recognition.* CVPR 2016. arXiv:1512.03385.
> 复现范围：§4.2 "CIFAR-10 and Analysis" 与 Table 6 / Fig. 6。

## 1. 复现目标

1. 用论文的 CIFAR 版 ResNet（depth = 6n + 2，16/32/64 通道三段）复现
   Table 6 中 ResNet-20 / ResNet-32 / ResNet-56 的测试误差；
2. 复现 Fig. 6 的对照实验：同深度的 plain network（去掉 shortcut）
   与 residual network 的训练损失、测试误差曲线。

## 2. 论文协议（§4.2）

| 项目 | 论文设置 | 本实现 |
|---|---|---|
| 数据 | CIFAR-10，50k 训练 / 10k 测试 | 同（`data/cifar10_uint8.npz`） |
| 输入 | 32×32，逐像素减去训练集均值图像 | 同 |
| 增强 | 四周补 4 像素零，随机裁 32×32，随机水平翻转 | 同（GPU 批量增强） |
| 主干 | 3×3 conv, 16 filters；三段各 n 个 basic block，通道 16/32/64；GAP + FC | 同（`src/cifar_resnet.py`） |
| shortcut | option A：零填充恒等映射，跨 stage 时 stride 2 | 同（另留 option B 供消融） |
| 优化器 | SGD, momentum 0.9, weight decay 1e-4 | 同 |
| batch / lr | 128 / 0.1，32k 与 48k 迭代时 ×0.1 | 同 |
| 总迭代 | 64k | 同 |
| 正则 | 无 dropout，conv 后接 BN，He 初始化 | 同 |

模型深度与参数量（与论文 Table 6 一致）：

| 模型 | n | 参数量 |
|---|---:|---:|
| ResNet-20 | 3 | 0.27 M |
| ResNet-32 | 5 | 0.46 M |
| ResNet-56 | 9 | 0.85 M |
| ResNet-110 | 18 | 1.7 M |

## 3. 与论文的差异（如实说明）

1. **训练/验证划分**：论文用 45k/5k 划分来“确定 64k 这个迭代数”，最终模型
   仍在 50k 全量训练集上训练、10k 测试集上评估；本实现直接固定 64k 迭代，
   不做验证集挑选，与论文最终的训练/测试口径一致。
2. **重复次数**：每个配置只跑一次（固定种子 2026），未做多次平均；
   论文对 ResNet-110 报告了 5 次运行的均值与标准差。
3. **测试方式**：单视图 32×32 测试，与论文一致；未使用 10-crop 或多尺度测试。
4. **硬件**：论文用 2 张 GPU、每张 batch 64（合计 128）；本实现单卡
   batch 128，梯度统计等价。

## 4. 复现过程中踩到的两个坑（重要）

1. **`torchvision.transforms.v2.RandomCrop` 在批张量上整批共享裁剪参数。**
   第 1 版实现把 `[B,3,32,32]` 整批喂给 v2 的 `RandomCrop`/`RandomHorizontalFlip`，
   实测同一 batch 的 128 张图拿到**同一个裁剪偏移、同一个翻转决定**，
   增强多样性只有论文的 1/128。后果是训练 loss 压到 0.009、ResNet-56
   测试误差比论文高 1.8 个点。第 2 版改为向量化 gather 的逐样本实现
   （`augment_batch`），每张图独立采样偏移与翻转。

2. **逐像素均值必须在裁剪之前减。** 论文是“图像减均值 → 补 4 像素 → 随机裁剪”，
   若先裁剪再减原图坐标下的均值图像，裁剪位移会让均值图像错位，
   相当于给每张图叠加一个随机的低频偏置。

另外：同一份代码、同一个种子，两次进程跑出来的曲线在 200 次迭代后就开始分叉
（cuDNN 卷积的非确定性），所以单次结果本身带零点几到 1 个点的波动，
深层网络更明显。第 1 版结果保留在 `outputs/repro_v1_batchaug/` 以便对照。

## 5. 运行方式

```powershell
# 单个模型（论文协议：64k 迭代）
python src/train_repro.py --depth 20 --iters 64000 --eval-every 500 --out outputs/repro/resnet20
python src/train_repro.py --depth 20 --plain --iters 64000 --eval-every 500 --out outputs/repro/plain20

# 一键跑完 5 个配置（ResNet-20/32/56 + plain-20/56）
powershell -ExecutionPolicy Bypass -File run_repro_v2.ps1

# 出图与汇总表
python src/plot_repro.py
```

## 6. 结果

测试集（10k 张）上的分类误差，单次运行、种子 2026：

| 模型 | 参数量 | 论文 Table 6 | 本次复现 | 差值 |
|---|---:|---:|---:|---:|
| ResNet-20 | 0.27 M | 8.75% | **8.41%** | −0.34 |
| ResNet-32 | 0.46 M | 7.51% | **8.17%** | +0.66 |
| ResNet-56 | 0.85 M | 6.97% | **7.31%** | +0.34 |
| Plain-20 | 0.27 M | — | 9.94% | — |
| Plain-56 | 0.85 M | — | 15.04% | — |

三个 ResNet 的平均绝对偏差 0.45 个百分点，深度趋势（20 → 56 层误差
8.41% → 7.31%）与论文一致。

**退化现象复现**：同深度下 plain-56（15.04%）比 ResNet-56（7.31%）
差 7.7 个点；plain-56 的训练损失长期停留在 0.33 左右，而 ResNet-56
降到 0.007，对应论文 Fig. 1/Fig. 6 的结论——加深 plain 网络不是过拟合，
而是优化变难。

**方差说明**：ResNet-32 前后跑过三次（7.79% / 8.51% / 8.17%），
后两次的差异来自中断续跑与单次训练本身的波动；表中取完整跑完 64k 的
8.17%。论文对 ResNet-110 报告过 5 次运行的均值±标准差（6.61±0.16），
说明单次结果本来就有这个量级的抖动。

图表：`outputs/repro/fig_repro_curves.png`（对应论文 Fig. 6 的
训练损失/测试误差曲线）、`outputs/repro/fig_repro_compare.png`
（与 Table 6 的柱状对比）、`outputs/repro/verify.csv`（逐类精度复核）。

## 7. 结论

在单卡、batch 128、64k 迭代的论文协议下，ResNet-20/32/56 的测试误差
与论文相差 0.34–0.66 个百分点；plain/residual 的退化对比也成功复现。
主要偏差来源：单卡 batch 128（论文为双卡各 64，BN 统计量不同）、
单次运行方差、以及未做 45k/5k 验证集挑选。
