# 基于残差学习的 CIFAR-10 图像分类复现

《深度学习》课程期中作业。本仓库按 He 等人 2016 年 CVPR 论文
[Deep Residual Learning for Image Recognition](https://arxiv.org/abs/1512.03385)
第 4.2 节的协议，在 CIFAR-10 上复现 ResNet-20/32/56，并用同深度的 plain 网络
复现论文 Fig. 1 / Fig. 6 的“退化现象”。

完整报告：[DOCX](report/03班_24050736_倪宇臣_深度学习期中报告.docx) /
[PDF](report/03班_24050736_倪宇臣_深度学习期中报告.pdf)；复现说明：[docs/REPRODUCTION.md](docs/REPRODUCTION.md)。

## 结果

| 模型 | 参数量 | 论文 Table 6 | 本次复现 | 差值 |
|---|---:|---:|---:|---:|
| ResNet-20 | 0.27 M | 8.75% | **8.41%** | −0.34 |
| ResNet-32 | 0.46 M | 7.51% | **8.17%** | +0.66 |
| ResNet-56 | 0.85 M | 6.97% | **7.31%** | +0.34 |
| Plain-20 | 0.27 M | — | 9.94% | — |
| Plain-56 | 0.85 M | — | 15.04% | — |

三个 ResNet 与论文平均相差 0.45 个百分点；同深度 plain-56 比 ResNet-56 差 7.73 个点，
训练损失停在 0.33（ResNet-56 为 0.007），复现了“退化来自优化困难而非过拟合”的结论。

![训练曲线](outputs/repro/fig_repro_curves.png)

![与论文对比](outputs/repro/fig_repro_compare.png)

## 复现过程中的一个坑

`torchvision.transforms.v2.RandomCrop` 作用在 `[B, C, H, W]` 批张量上时，
**整个 batch 共享同一个裁剪偏移**（水平翻转同理）。等价于每批只做一次增强，
多样性只有论文的 1/128。改成向量化 gather 的逐样本增强后，ResNet-56 的测试误差
从 8.81% 降到 7.31%。细节见 `docs/REPRODUCTION.md`。

## 目录

```text
src/cifar_resnet.py       论文版 CIFAR ResNet（6n+2、option A 捷径、plain 变体）
src/train_repro.py        64k 迭代训练循环（逐样本增强、SGD、学习率阶梯）
src/verify_repro.py       从 final.pt 独立重算测试误差
src/plot_repro.py         训练曲线、Table 6 对比图、SUMMARY.md
src/repro_analysis.py     混淆矩阵、逐类指标、t-SNE、错误样本
src/build_report_v2.py    生成课程报告 DOCX
outputs/repro/            每个配置的 config/summary/history 与全部图表
report/                   课程报告 DOCX / PDF
docs/REPRODUCTION.md      复现协议、差异说明与结果
```

## 环境

- Python 3.10.8，PyTorch 2.11.0+cu128，torchvision 0.26.0，CUDA 12.8，cuDNN 9.19
- numpy / matplotlib / scikit-learn / python-docx
- 参考硬件：RTX 5070 Laptop 8 GB，i9-14900HX，32 GB RAM

## 复现

```powershell
# 单个模型（论文协议：64k 迭代）
python src/train_repro.py --depth 56 --iters 64000 --eval-every 500 --out outputs/repro/resnet56
python src/train_repro.py --depth 56 --plain --iters 64000 --eval-every 500 --out outputs/repro/plain56

# 一键跑完 5 个配置
powershell -NoProfile -ExecutionPolicy Bypass -File run_repro_v2.ps1

# 汇总表与图
python src/plot_repro.py
python src/repro_analysis.py

# 重新生成报告
python src/build_report_v2.py
```

数据来源：CIFAR-10 官方页面 <https://www.cs.toronto.edu/~kriz/cifar.html>；
本工程为下载速度使用 Hugging Face 镜像 `uoft-cs/cifar10` 的 parquet 版本，
内容与官方 CIFAR-10 一致（脚本 `src/download_cifar.py`、`src/prepare_data.py`）。

## 引用

```bibtex
@inproceedings{he2016resnet,
  title={Deep Residual Learning for Image Recognition},
  author={He, Kaiming and Zhang, Xiangyu and Ren, Shaoqing and Sun, Jian},
  booktitle={CVPR},
  pages={770--778},
  year={2016}
}
```
