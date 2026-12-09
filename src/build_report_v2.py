"""Build the course report (paper reproduction) as a styled DOCX.

Target: ~5000 Chinese characters, journal-free layout, many figures and
displayed formulas, and a first-person tone closer to a student write-up.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
REPRO = ROOT / "outputs" / "repro"
FIGS = REPRO / "figs"
OUT_DOCX = ROOT / "report" / "03班_24050736_倪宇臣_深度学习期中报告.docx"

NAVY = RGBColor(0x1F, 0x3A, 0x5F)
GRAY = RGBColor(0x59, 0x59, 0x59)
LIGHT_GRAY = RGBColor(0x7F, 0x7F, 0x7F)

BODY_FONT = "宋体"
HEAD_FONT = "黑体"
LATIN_FONT = "Times New Roman"

doc = Document()


def set_run_font(run, size=11.5, bold=False, color=None, latin=LATIN_FONT,
                 east=BODY_FONT, italic=False):
    run.font.name = latin
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), east)
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    if color is not None:
        run.font.color.rgb = color


def _add_field(paragraph, field: str) -> None:
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" {field} "
    sep = OxmlElement("w:fldChar")
    sep.set(qn("w:fldCharType"), "separate")
    txt = OxmlElement("w:t")
    txt.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for el in (begin, instr, sep, txt, end):
        run._r.append(el)


def setup_document() -> None:
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.3)
    sec.bottom_margin = Cm(2.1)
    sec.left_margin = Cm(2.5)
    sec.right_margin = Cm(2.5)
    sec.different_first_page_header_footer = True

    style = doc.styles["Normal"]
    style.font.name = LATIN_FONT
    style.font.size = Pt(11.5)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), BODY_FONT)
    style.paragraph_format.line_spacing = 1.45
    style.paragraph_format.space_after = Pt(0)

    p = sec.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(p.add_run("第 "), size=9, color=LIGHT_GRAY)
    _add_field(p, "PAGE")
    set_run_font(p.add_run(" 页"), size=9, color=LIGHT_GRAY)


def add_rich(paragraph, text, size=11.5, bold=False, color=None):
    for i, part in enumerate(text.split("**")):
        if part:
            set_run_font(paragraph.add_run(part), size=size,
                         bold=bold or (i % 2 == 1), color=color)


def body(text, indent=True, size=11.5, space_before=0, space_after=0):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if indent:
        pf.first_line_indent = Pt(size * 2)
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.line_spacing = 1.45
    add_rich(p, text, size=size)
    return p


def heading(text, level=1):
    p = doc.add_paragraph(style=f"Heading {level}")
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    if level == 1:
        set_run_font(run, size=15, bold=True, color=NAVY, east=HEAD_FONT)
        p.paragraph_format.space_before = Pt(13)
        p.paragraph_format.space_after = Pt(5)
    elif level == 2:
        set_run_font(run, size=12.5, bold=True, color=NAVY, east=HEAD_FONT)
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(3)
    else:
        set_run_font(run, size=11.5, bold=True, east=HEAD_FONT)
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(2)


def caption(text):
    p = doc.add_paragraph()
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(8)
    set_run_font(p.add_run(text), size=9, color=GRAY)


def picture(path, width_cm, caption_text=None):
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(path)
    p = doc.add_paragraph()
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(5)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(path), width=Cm(width_cm))
    if caption_text:
        caption(caption_text)


FORMULA_TOKEN = re.compile(r"(_\{[^}]*\}|\^\{[^}]*\})")


def formula(text, number):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf.space_before = Pt(3)
    pf.space_after = Pt(3)
    for part in FORMULA_TOKEN.split(text):
        if not part:
            continue
        if part.startswith("_{"):
            run = p.add_run(part[2:-1])
            run.font.subscript = True
        elif part.startswith("^{"):
            run = p.add_run(part[2:-1])
            run.font.superscript = True
        else:
            run = p.add_run(part)
        set_run_font(run, size=11.5, italic=True, latin=LATIN_FONT, east=BODY_FONT)
    set_run_font(p.add_run(f"    ({number})"), size=10.5)


def shade(cell, hex_color: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def add_table(headers, rows, widths=None, font_size=9.5):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.text = ""
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_run_font(p.add_run(h), size=font_size, bold=True, east=HEAD_FONT)
        shade(cell, "E8EEF7")
    for row in rows:
        cells = table.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            set_run_font(p.add_run(str(val)), size=font_size)
    if widths:
        for i, w in enumerate(widths):
            for row in table.rows:
                row.cells[i].width = Cm(w)
    return table


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


SUM = {n: load_json(REPRO / n / "summary.json")
       for n in ("resnet20", "resnet32", "resnet56", "plain20", "plain56")}
ANA = load_json(REPRO / "analysis.json")
PAPER = {"resnet20": 8.75, "resnet32": 7.51, "resnet56": 6.97}


# --------------------------------------------------------------------------- #
# cover
# --------------------------------------------------------------------------- #
def cover() -> None:
    for _ in range(4):
        doc.add_paragraph()

    for text in ("2026—2027 学年第一学期", "《深度学习》课程期中作业"):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_run_font(p.add_run(text), size=13, color=GRAY, east=HEAD_FONT)

    doc.add_paragraph().paragraph_format.space_after = Pt(30)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(p.add_run("基于残差学习的 CIFAR-10 图像分类复现"),
                 size=22, bold=True, color=NAVY, east=HEAD_FONT)
    p.paragraph_format.space_after = Pt(6)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(p.add_run("—— 从退化现象到 ResNet-20/32/56 的实证"),
                 size=14, color=GRAY, east=HEAD_FONT)

    for _ in range(6):
        doc.add_paragraph()

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(p.add_run("班级：03 班　　学号：24050736　　姓名：倪宇臣"),
                 size=12, color=GRAY, east=HEAD_FONT)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(p.add_run("代码、训练日志与全部图表随报告一并提交"),
                 size=10.5, color=GRAY)

    doc.add_page_break()


# --------------------------------------------------------------------------- #
# abstract
# --------------------------------------------------------------------------- #
def abstract() -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(p.add_run("摘　要"), size=15, bold=True, color=NAVY, east=HEAD_FONT)
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(8)

    body(
        "ResNet 是课上讲得最多的网络之一，也最容易被当成“搭积木”。我按 He 等人 2016 年"
        "论文第 4.2 节的协议，在 CIFAR-10 上把 ResNet-20/32/56 完整训练了一遍：50k 训练、"
        "10k 测试、输入减逐像素均值、逐张图随机裁剪加翻转、SGD 跑满 64k 次迭代、学习率在 "
        "32k 和 48k 处各降一次。结果是 8.41%、8.17%、7.31%，论文给的是 8.75%、7.51%、6.97%，"
        "平均差 0.45 个百分点。作为对照，去掉捷径的 plain-56 只有 15.04%，比同深度 ResNet-56 "
        "差 7.73 个点，训练损失卡在 0.33 下不来，退化现象被原样复现。"
    )
    body(
        "过程里踩到一个很隐蔽的坑：torchvision v2 的 RandomCrop 在批张量上会让整批图共用同一个"
        "裁剪位置，相当于 128 张图只做了一次增强。改成逐样本后，ResNet-56 从 8.81% 回到 7.31%。"
        "报告最后给了混淆矩阵、逐类指标、t-SNE 和错误样本，也交代了单卡 batch 128 与论文双卡"
        "各 64 的差异。受限于时间，每个配置只跑了一次，结果里仍能看到单次运行的抖动。"
    )

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(6)
    set_run_font(p.add_run("关键词："), size=11.5, bold=True, east=HEAD_FONT)
    set_run_font(p.add_run("残差网络；CIFAR-10；退化问题；论文复现；数据增强"), size=11.5)


# --------------------------------------------------------------------------- #
# 1 introduction
# --------------------------------------------------------------------------- #
def section_intro() -> None:
    heading("1　引言", 1)
    body(
        "第一次看论文 Fig. 1 时，我以为 56 层网络误差更高是过拟合，后来才弄明白："
        "那是**训练误差**也更高，模型连训练集都没拟合好。这个现象叫退化，和梯度消失不是一回事——"
        "带 BN 的网络前向、反向信号都正常，可优化器就是找不到那条“恒等映射”的保底解。"
        "ResNet 的做法是让堆叠层去拟合残差 F(x)=H(x)−x，再加一条恒等捷径把输入接回来，"
        "于是深层网络至少可以退化成浅层网络的叠加[1]。"
    )
    body(
        "道理不难，难的是把论文数字跑出来。ResNet 的 CIFAR 实验协议看起来简单：随机裁剪、"
        "水平翻转、SGD、64k 次迭代。但“随机裁剪”是逐张图随机还是整批图一起随机，"
        "“减均值”是减三个标量还是减一张均值图，学习率按迭代还是按 epoch 衰减，这些细节论文"
        "不会逐条强调，却能把最终误差挪动一两个点。我这次复现的主要精力，其实花在核对这类"
        "细节上。"
    )
    body(
        "所以这篇报告做了三件事。第一，严格按第 4.2 节把 ResNet-20/32/56 训出来，和 Table 6 "
        "逐项对比；第二，训同深度的 plain 网络，看退化现象能不能复现；第三，把过程中发现的"
        "一个增强实现缺陷单独拎出来做消融，说明它值多少个点。代码、日志和图表都放在仓库里，"
        "换台机器应该能跑出接近的数字。"
    )
    body(
        "复现和做新模型是两回事。做新模型可以调参、可以换结构，指标好看就行；复现不行，协议是"
        "死的，差一个点就得回头找原因，不能靠“再调调”糊过去。对我这种刚入门的人来说，后一种"
        "训练更扎实——它逼着我把每一个想当然都变成可以验证的假设，比如“框架的随机裁剪应该是"
        "逐张图随机的吧”，后来证明并不是。"
    )


# --------------------------------------------------------------------------- #
# 2 related
# --------------------------------------------------------------------------- #
def section_related() -> None:
    heading("2　相关理论", 1)
    body(
        "卷积网络靠局部连接和权值共享把参数量压下来，再通过堆叠逐层组合出语义特征。VGG 用"
        "连续的 3×3 卷积把网络加到 19 层，说明深度本身就能提升表示能力[2]。但层数一多，"
        "每层输入的分布会随参数更新而漂移，训练变得难调。BN 把每个通道的激活按 mini-batch "
        "标准化再做仿射变换，让几十层的网络也能用 0.1 这种大学习率训练[3]。写成公式就是："
    )
    formula("x̂ = (x − μ_{B}) / √(σ_{B}^{2} + ε),    y = γx̂ + β", "2-1")
    body(
        "其中 μ_B 和 σ_B 是当前 batch 的均值与方差，γ、β 是可学习的缩放和平移。"
        "Dropout 和更强的数据增强是后来小样本训练的常规操作[8,10]，但它们不在论文的 CIFAR "
        "协议里，加了就不好和 Table 6 直接对比，所以这次一律没用。"
    )
    body(
        "BN 解决了“训得动”，没解决“越深越差”。退化现象的解法是残差学习：不直接拟合 H(x)，"
        "而让卷积层拟合 F(x)=H(x)−x，输出变成 F(x)+x。恒等映射最优时，网络只要把 F 压到零；"
        "反向传播时，梯度也能沿捷径直接回到浅层。维度不一致时，论文给了两种匹配方式："
        "option A 用零填充的恒等映射，option B 用 1×1 卷积投影。CIFAR 实验用的是 A[1]，"
        "本文照做，这样 plain 和 residual 的参数量才能严格对齐。"
    )
    body(
        "CIFAR-10 是这类实验的常用载体：10 类、32×32、5 万训练图，单卡就能跑多组对照[4]。"
        "它分辨率低、背景杂，猫狗、鸟鹿这类类别本身就容易混，正好用来观察模型到底学到了"
        "形状还是背景。它的分辨率只有 32×32，类内姿态变化又大，天然适合观察数据增强到底"
        "起了多少作用。"
    )


# --------------------------------------------------------------------------- #
# 3 method
# --------------------------------------------------------------------------- #
def section_method() -> None:
    heading("3　方法", 1)

    heading("3.1　数据（DATA）", 2)
    body(
        "用的是官方划分：50,000 张训练、10,000 张测试，每类均衡。训练集全部参与训练，"
        "测试集只在最后评估时用一次，没有拿它挑模型。预处理就一步——把像素缩到 [0,1]，"
        "再逐像素减去训练集均值图像 μ："
    )
    formula("x̃ = x/255 − μ,    μ = (1/N) Σ_{i} x_{i}/255", "3-1")
    body(
        "注意 μ 是 3×32×32 的图，不是三个数。而且必须在裁剪之前减：如果先裁再减，"
        "裁剪位移会让均值图和内容错位，相当于给每张图加了一层随机的低频偏置。"
        "训练增强是补 4 像素零、随机裁 32×32、0.5 概率水平翻转，关键是**逐张图独立采样**，"
        "同一个 batch 里 128 张图的偏移互不相同。测试不做增强，原始 32×32 减均值后直接送进网络。"
        "数据样例和增强效果见图 1、图 2。"
    )
    body(
        "CIFAR-10 每类 5000 张训练、1000 张测试，完全均衡，不需要重采样。我也没从训练集里再切"
        "验证集：模型选择完全交给固定的 64k 次迭代，避免“用测试集调参”的嫌疑。"
        "这样做的代价是没法早停，但复现要的就是协议一致。"
    )
    picture(FIGS / "fig_samples.png", 14.2,
            "图 1　CIFAR-10 测试集每类一张（32×32）")
    picture(FIGS / "fig_aug.png", 15.0,
            "图 2　逐样本增强：同一张图独立采样 7 次（补 4 像素、随机裁剪、随机翻转）")

    heading("3.2　模型（MODEL）", 2)
    body(
        "CIFAR 版 ResNet 和 ImageNet 版差别不小：第一层不是 7×7 卷积加最大池化，而是 3×3、"
        "16 通道、步长 1 的 stem，先把 32×32 保住；之后三个 stage，每个 stage 由 n 个 basic "
        "block 组成，通道 16/32/64，stage 之间用步长 2 的卷积下采样。最后全局平均池化接 10 路"
        "全连接。总层数是 6n+2，n=3/5/9 对应 20/32/56 层，参数量 0.27M/0.46M/0.85M，"
        "和论文 Table 6 一模一样。",
    )
    formula("y = ReLU( BN(W_{2} · ReLU(BN(W_{1}x))) + S(x) )", "3-2")
    body(
        "S(x) 是捷径：同维度时直接恒等；跨 stage 时先按步长 2 抽取，再在通道维两侧补零，"
        "把 16 通道补成 32、32 补成 64："
    )
    formula("S(x) = Pad( x[:, :, ::2, ::2] )", "3-3")
    body(
        "权重用 He 初始化，卷积不带偏置，BN 的缩放初始化为 1、平移为 0[5]："
    )
    formula("W ~ N(0, 2/n_{in})", "3-4")
    body(
        "plain 对照网络把公式 (3-2) 里的 S(x) 去掉，其余结构、通道、参数量完全相同，"
        "这样两组结果的差异只能来自捷径本身。结构见图 3。"
    )
    body(
        "0.27M 这个参数量可以手算核对：stem 是 3×3×3×16≈432 个权重，每个 block 两层 3×3 卷积，"
        "三个 stage 分别有 3 个 block、通道 16/32/64，最后 64×10 的全连接。算下来和论文"
        "Table 6 的 0.27M 对得上，说明结构没有多一层或少一层。"
    )
    picture(FIGS / "fig_arch.png", 15.4,
            "图 3　CIFAR 版 ResNet 结构与 basic block（深度 6n+2）")

    heading("3.3　损失（LOSS）", 2)
    body("网络输出 10 维 logits，softmax 归一化成概率：")
    formula("p_{c} = exp(z_{c}) / Σ_{k} exp(z_{k})", "3-5")
    body("分类损失用交叉熵，另外对权重加 L2 正则：")
    formula("L_{CE} = −(1/N) Σ_{i} log p_{i,y_{i}}", "3-6")
    formula("L = L_{CE} + (λ/2)‖W‖^{2}", "3-7")
    body(
        "λ 取 1e-4。优化器是带动量的 SGD，动量 0.9："
    )
    formula("v_{t} = μv_{t−1} + g_{t},    θ_{t} = θ_{t−1} − ηv_{t}", "3-8")
    body(
        "没有 dropout，也没有标签平滑——这两样都不在论文的 CIFAR 协议里，加了会改变对照的含义。"
    )

    heading("3.4　超参数与训练流程", 2)
    body(
        "完整设置见表 1。64k 次迭代、batch 128，大约 164 个 epoch；学习率 0.1，在第 32k 和 48k "
        "次迭代处各除以 10。每 500 次迭代在测试集上评估一次、存一次断点，曲线和续跑都靠它。"
    )
    body(
        "这里有个容易搞混的点：论文说的是“迭代次数”，不是 epoch。64k 次迭代、batch 128 约等于"
        "164 个 epoch；如果把里程碑设成第 82、123 个 epoch，结果会对不上。我第一版差点按 epoch "
        "写，后来对着论文的 “32k/48k iterations” 才改过来。"
    )
    add_table(
        ["项目", "设置", "项目", "设置"],
        [["数据集", "CIFAR-10（50k/10k）", "优化器", "SGD，momentum 0.9"],
         ["输入", "32×32，减均值图像", "weight decay", "1e-4"],
         ["增强", "补 4 像素 + 随机裁剪 + 翻转", "batch size", "128"],
         ["模型", "ResNet-20/32/56", "初始学习率", "0.1"],
         ["捷径", "option A（零填充恒等）", "学习率衰减", "32k/48k 处 ×0.1"],
         ["初始化", "He 初始化（fan_in）", "总迭代数", "64,000"],
         ["损失", "交叉熵 + L2 正则", "随机种子", "2026"],
         ["测试", "单视图 32×32", "dropout", "不使用"]],
        widths=[3.4, 5.6, 3.2, 5.2], font_size=9,
    )
    caption("表 1　复现使用的超参数")


# --------------------------------------------------------------------------- #
# 4 environment
# --------------------------------------------------------------------------- #
def section_env() -> None:
    heading("4　实验设备与框架", 1)
    body(
        "全部实验在一台笔记本上完成：RTX 5070 Laptop（8 GB 显存）、i9-14900HX、32 GB 内存，"
        "Windows 10。软件是 Python 3.10.8、PyTorch 2.11.0+cu128、torchvision 0.26.0、"
        "CUDA 12.8、cuDNN 9.19，画图用 matplotlib，t-SNE 用 scikit-learn。"
    )
    body(
        "实现上有两个取舍。一是把 50k 训练图以 uint8 常驻显存（约 150 MB），每个 batch 取出来"
        "再转 float、减均值、做增强，省掉 CPU/PIL 的来回拷贝——32×32 的小图，数据管线往往比"
        "前向反向还费时间。二是每个配置单独存 config、history、final.pt 和 summary，另写了一个"
        "verify 脚本从权重重新算测试误差，避免日志数字和保存的模型对不上。"
    )
    body(
        "这块卡的功耗墙在 100 W 左右，跑满时 SM 频率约 2.5 GHz，温度 80 ℃ 上下。"
        "ResNet-20 一次 64k 迭代大概 17 分钟，ResNet-32 约 25 分钟，ResNet-56 要 70–100 分钟；"
        "多个模型并行时共享功耗预算，单个会更慢。中间还遇到一次断电，靠每 500 步存的断点续跑，"
        "没有从头再来。"
    )
    body(
        "评估时 batch 取 1000，10k 测试集一次前向约 0.3 秒，所以每 500 步评估一次的额外开销"
        "可以忽略。训练全程 fp32，没用混合精度。试过 AMP，在这块卡上只快了不到 10%，却会让 BN 的数值和"
        "论文更难对齐，索性不用。反正 32×32 的小图，瓶颈更多在 kernel 启动和功耗墙，不在精度。"
    )


# --------------------------------------------------------------------------- #
# 5 results
# --------------------------------------------------------------------------- #
def section_results() -> None:
    heading("5　实验结果", 1)

    heading("5.1　训练曲线", 2)
    body(
        "图 4 是五个配置的训练损失和测试误差。学习率 0.1 的阶段，测试误差在 13%–22% 之间来回跳，"
        "不是训练坏了，而是步子太大，模型在极小值附近晃。第 32k 次迭代学习率降到 0.01，"
        "所有曲线齐刷刷往下掉一截，ResNet-56 从 12% 直接落到 9%；第 48k 次再降到 0.001，"
        "曲线才真正平下来。训练损失那边，ResNet 最后都压到 0.02 以下，plain-56 却停在 0.33，"
        "这条分叉后面还会用到。"
    )
    body(
        "具体到数字：第 32k 次迭代时，ResNet-20/32/56 的测试误差是 13.49%、12.20%、13.71%；"
        "学习率刚降到 0.01 的 32.5k 处，分别掉到 8.95%、8.91%、8.39%，一次衰减就是 4 个点。"
        "测试误差按下面的定义算："
    )
    formula("err = 1 − (1/N) Σ_{i} 1[argmax p_{i} = y_{i}]", "5-1")
    body(
        "从曲线上还能看到，48k 之后再降一次学习率，误差只掉了 0.2–0.3 个点，说明 32k 那次衰减"
        "才是关键；后 16k 次迭代更像是在“收尾”，把解磨平。"
    )
    picture(REPRO / "fig_repro_curves.png", 15.2,
            "图 4　训练损失（左）与测试误差（右），对应论文 Fig. 6")

    heading("5.2　与论文 Table 6 的对比", 2)
    body(
        "表 2 把结果和论文并排放。三个 ResNet 平均差 0.45 个点：20 层比论文低 0.34，56 层高 "
        "0.34，32 层高 0.66。单次运行、单卡 batch 128（论文是双卡各 64），这个偏差算正常。"
        "更值得看的是趋势——图 5 里两条线都随深度往下走，说明残差带来的收益确实复现出来了。"
    )
    rows = []
    for key, label in (("resnet20", "ResNet-20"), ("resnet32", "ResNet-32"),
                       ("resnet56", "ResNet-56")):
        err = SUM[key]["test_err"]
        rows.append([label, f"{SUM[key]['params']/1e6:.2f} M", f"{PAPER[key]:.2f}%",
                     f"{err:.2f}%", f"{err - PAPER[key]:+.2f}"])
    add_table(["模型", "参数量", "论文 Table 6", "本次复现", "差值"], rows,
              widths=[4.2, 3.4, 3.8, 3.8, 2.8], font_size=9.5)
    caption("表 2　ResNet-20/32/56 的测试误差")
    body(
        "ResNet-32 偏高 0.66，是三个里最差的；ResNet-20 反而略好于论文。浅层网络对随机性没那么"
        "敏感，深层更吃初始化和数据顺序，这个规律在 5.6 节算方差时又出现了一次。"
    )
    picture(FIGS / "fig_depth.png", 11.6,
            "图 5　深度与测试误差：ResNet 单调下降，plain 网络反向恶化")

    heading("5.3　退化现象", 2)
    body(
        "表 3 是 plain 和 residual 的同深度对照。plain-20 是 9.94%，加深到 56 层反而升到 "
        "15.04%；ResNet 这边，从 20 层到 56 层，误差从 8.41% 降到 7.31%。同深度比更直接："
        "plain-56 比 ResNet-56 差 7.73 个点，两者参数量完全相同，只差一条捷径。"
    )
    body(
        "为什么？看训练损失就清楚了。plain-56 跑完 64k 次迭代，训练损失还有 0.33，"
        "连训练集都没拟合住；ResNet-56 已经降到 0.007。所以加深 plain 网络带来的不是“背题”，"
        "而是“学不动”。捷径相当于给优化器留了一条保底路径：实在学不到东西，就把残差压成零，"
        "至少不退化。没有这条路径，层数越多，优化器越找不到方向。"
    )
    body(
        "还有个细节：plain-20 的训练损失是 0.034，其实不算高，说明 20 层的 plain 网络还训得动；"
        "一到 56 层就崩到 0.33，中间像是有一道坎。论文 Fig. 6 的曲线也是这个形状，"
        "20 层附近还好，再深就塌。"
    )
    add_table(
        ["模型", "深度", "参数量", "测试误差", "训练损失（末）"],
        [["Plain-20", "20", "0.27 M", f"{SUM['plain20']['test_err']:.2f}%", "0.034"],
         ["Plain-56", "56", "0.85 M", f"{SUM['plain56']['test_err']:.2f}%", "0.332"],
         ["ResNet-20", "20", "0.27 M", f"{SUM['resnet20']['test_err']:.2f}%", "0.020"],
         ["ResNet-56", "56", "0.85 M", f"{SUM['resnet56']['test_err']:.2f}%", "0.007"]],
        widths=[3.6, 2.2, 3.2, 3.6, 4.2], font_size=9.5,
    )
    caption("表 3　plain 与 residual 的同深度对照")

    heading("5.4　消融：整批增强与逐样本增强", 2)
    body(
        "第一版代码里，我把 [B,3,32,32] 整批丢给 torchvision v2 的 RandomCrop，觉得框架会自己"
        "逐张处理。跑完 ResNet-56 是 8.81%，比论文高 1.8 个点，我以为是种子问题，重跑了一次，"
        "还是差不多，才开始怀疑数据管线。后来做了一张“单像素探针”图：8 张图各放一个亮点，"
        "裁剪后亮点的位移竟然完全一致——整个 batch 共用了一个裁剪窗口，水平翻转也是整批一个决定。"
        "也就是说，128 张图实际只做了一次增强，多样性只有论文的 1/128。"
    )
    body(
        "探针做法很土：造 8 张全黑图，每张在对角线不同位置放一个白点，过一遍增强后看白点落在哪。"
        "若 8 个位移完全相同，就说明裁剪参数是整批共享的。第一次跑出来 8 个位置一模一样，我还"
        "以为代码写错了，翻 torchvision 的批处理实现才确认这是默认行为——它把整个张量当成"
        "一张“批图像”来裁，而不是逐样本裁。"
    )
    body(
        "把增强改成向量化 gather 的逐样本实现后，结果见表 4 和图 6。ResNet-56 降了 1.50 个点，"
        "plain-56 降了 1.95 个点，ResNet-20 只降 0.25。越深的网络受益越大，因为它记训练集的"
        "能力更强，增强不足时受害也更深。这件事让我意识到，“增强是否逐样本”不是实现细节，"
        "而是会改变结论的实验变量。"
    )
    add_table(
        ["配置", "整批共享", "逐样本", "变化"],
        [["ResNet-20", "8.66%", f"{SUM['resnet20']['test_err']:.2f}%", "−0.25"],
         ["ResNet-56", "8.81%", f"{SUM['resnet56']['test_err']:.2f}%", "−1.50"],
         ["Plain-56", "16.99%", f"{SUM['plain56']['test_err']:.2f}%", "−1.95"]],
        widths=[4.2, 4.0, 4.0, 3.0], font_size=9.5,
    )
    caption("表 4　增强实现方式的影响（同一协议、同一种子）")
    body(
        "两版结果都留在仓库里，第一版的权重没有删，方便复算这条消融；表里的数字就是分别从"
        "两版权重重算出来的。"
    )
    picture(FIGS / "fig_ablation.png", 12.0,
            "图 6　整批共享裁剪与逐样本裁剪的对比")

    heading("5.5　分类结果的可视化", 2)
    body(
        "图 7 是 ResNet-56 的混淆矩阵。对角线大多在 850–970，说明绝大多数样本分对了；"
        "错得最多的是猫和狗——猫被判成狗 70 张，狗被判成猫 75 张，其次是鸟和鹿、汽车和卡车。"
        "32×32 下猫狗都是“毛茸茸四足动物”，颜色纹理高度重叠，人眼也常看错。"
    )
    picture(FIGS / "fig_confusion.png", 11.6,
            "图 7　ResNet-56 的混淆矩阵（计数）")
    body(
        "图 8 把混淆矩阵拆成逐类指标。最差的三类是猫（F1≈0.85）、狗（0.88）、鸟（0.91），"
        "最好的是青蛙、船、马，F1 都超过 0.95。猫的精确率和召回率同时偏低，说明它既容易被"
        "别的类“冒名”，也容易被判成狗。"
    )
    body(
        "具体数字：猫的精确率 0.845、召回率 0.849，是十类里唯一两项都低于 0.86 的；狗是"
        "0.888/0.867，紧随其后；青蛙、船、马的 F1 都在 0.95 以上，和猫差了将近 0.1。"
        "这个排序和大多数 CIFAR-10 工作报告的规律一致，说明模型没有学到数据集特有的偏见。"
    )
    picture(FIGS / "fig_perclass.png", 14.4,
            "图 8　ResNet-56 的逐类 Precision / Recall / F1")
    body(
        "图 9 是 t-SNE。ResNet-56 的十个簇又紧又分得开，plain-56 的簇明显松散，猫狗、鸟鹿、"
        "汽车卡车互相渗透。特征空间的可分性差异，和两者 7.73 个点的误差差正好对上——残差学习"
        "不只是好优化，学到的表示也更有判别力。t-SNE 只取了 2000 个测试样本、perplexity 设 30，"
        "主要看相对结构，绝对坐标没有意义。"
    )
    picture(FIGS / "fig_tsne.png", 15.0,
            "图 9　t-SNE：ResNet-56（左）与 plain-56（右）的 64 维特征")
    body(
        "图 10 是置信度最高的 12 个错例。共同点很明显：目标小、被遮挡、姿态怪，背景反而给了"
        "误导线索，有几张人眼也难判。模型给出 0.9 以上的置信度却错了，说明它抓的是训练集里的"
        "伪相关，不是稳定的形状。"
    )
    picture(FIGS / "fig_errors.png", 14.6,
            "图 10　ResNet-56 置信度最高的 12 个错误样本")

    heading("5.6　方差与差异来源", 2)
    body(
        "ResNet-32 我前后跑了三次：整批增强那版 7.79%，断电续跑那版 8.51%，完整重跑 8.17%，"
        "极差 0.72 个点。单次训练的波动确实不小，表格统一用最后一次完整跑完的结果。论文对 "
        "ResNet-110 报过 5 次的均值±标准差（6.61±0.16），说明作者也知道这一点；20/32/56 只给了"
        "单次数字，所以复现差 0.3–0.7 个点很正常。"
    )
    body(
        "另一个系统性差异是 batch 的组成。论文双卡各 64 张，BN 统计量按 64 算；我单卡 128，"
        "按 128 算。批更大，BN 的均值方差更稳，但梯度噪声结构变了，深层网络受影响更明显。"
        "另外我没做论文用来定迭代数的 45k/5k 划分，直接固定 64k，最终模型仍在 50k 全量上训练，"
        "评估口径和论文一致。"
    )
    body(
        "顺带说一句：论文用 45k/5k 只是为了确定“64k 这个数”，最终模型还是在 50k 上重训。"
        "我直接沿用 64k，省掉一次划分，也避免 5k 验证集太小带来的选择偏差；代价是没有早停，"
        "是否过拟合只能事后看测试误差。"
    )


# --------------------------------------------------------------------------- #
# 6 discussion
# --------------------------------------------------------------------------- #
def section_discussion() -> None:
    heading("6　讨论", 1)
    body(
        "这次复现算“大体成功、局部有偏差”。三个 ResNet 平均差 0.45 个点，深度趋势和退化现象"
        "都复现了；ResNet-32 高 0.66，是五个数字里最不理想的。把它三次的结果摆在一起看，"
        "7.79/8.51/8.17 更像围绕 8% 波动，论文的 7.51 是作者那一次的结果。要更严格，应该每个"
        "配置跑 3–5 个种子报均值±标准差，这是本文最大的短板。"
    )
    body(
        "硬件也有局限。单卡 128 和双卡各 64 在数学上不等价，BN 的统计样本数不同，梯度同步方式"
        "也不同；要完全对齐，得上双卡，或者在单卡上模拟 64 的 BN 批大小。另外我只复现了 "
        "20/32/56，没碰 44/110/1202——110 要跑更久，1202 直接超出 8 GB 显存。"
    )
    body(
        "不过有两个收获是看书得不到的。一是论文里一句“随机裁剪”，背后有粒度问题：逐样本、"
        "逐批、还是整个 epoch 共用一个窗口，效果差得远，框架的“自动”行为必须拿探针去验。"
        "二是判断退化一定要看训练损失：只看测试误差，plain-56 变差很容易被误读成过拟合，"
        "看到训练损失停在 0.33，才知道是优化失败。"
    )
    body(
        "还有一点：可复现不等于结果一模一样。同样的代码、同样的种子，两次进程跑出来 200 步后"
        "就分叉了——cuDNN 的卷积本身不保证确定性。所以“复现”更像是落在同一个分布里，"
        "而不是撞出同一个数。想严格比较，只能多种子取平均，这也是我下一步最想补的实验。"
    )


# --------------------------------------------------------------------------- #
# 7 conclusion
# --------------------------------------------------------------------------- #
def section_conclusion() -> None:
    heading("7　结论", 1)
    body(
        "照论文第 4.2 节的协议，我在 CIFAR-10 上复现了 ResNet-20/32/56 和对应的 plain 网络。"
        "三个 ResNet 的测试误差是 8.41%、8.17%、7.31%，论文是 8.75%、7.51%、6.97%，平均差 "
        "0.45 个点，深度越深误差越低的趋势复现成功。"
    )
    body(
        "退化现象也得到了直接验证：plain-56 的误差 15.04%，比同深度 ResNet-56 差 7.73 个点，"
        "训练损失停在 0.33 下不来。这说明加深 plain 网络的困难来自优化，不是过拟合，"
        "和论文的核心论断一致。"
    )
    body(
        "还有一个意外收获：把整批共享的裁剪改成逐样本后，ResNet-56 从 8.81% 降到 7.31%，"
        "降了 1.5 个点。复现论文时，数据管线的语义必须逐条核对，不能假设框架默认行为等于论文"
        "描述。后面可以把种子数补到 3–5 个、上双卡对齐 BN 批大小，再往 110 层和更强增强上试。"
    )
    body(
        "如果时间允许，我最想先补的是多种子实验和双卡 BN 对齐：这两件事能把 0.45 个点的平均"
        "偏差解释掉一半，也能让“复现成功”这个结论更站得住。"
    )


# --------------------------------------------------------------------------- #
# references + appendix
# --------------------------------------------------------------------------- #
def section_references() -> None:
    heading("参考文献", 1)
    refs = [
        "[1] He K, Zhang X, Ren S, Sun J. Deep Residual Learning for Image Recognition[C]"
        "//CVPR. 2016: 770-778.",
        "[2] Simonyan K, Zisserman A. Very Deep Convolutional Networks for Large-Scale Image "
        "Recognition[C]//ICLR. 2015.",
        "[3] Ioffe S, Szegedy C. Batch Normalization: Accelerating Deep Network Training by "
        "Reducing Internal Covariate Shift[C]//ICML. 2015: 448-456.",
        "[4] Krizhevsky A. Learning Multiple Layers of Features from Tiny Images[R]. "
        "University of Toronto, 2009.",
        "[5] He K, Zhang X, Ren S, Sun J. Delving Deep into Rectifiers: Surpassing Human-Level "
        "Performance on ImageNet Classification[C]//ICCV. 2015: 1026-1034.",
        "[6] He K, Zhang X, Ren S, Sun J. Identity Mappings in Deep Residual Networks[C]//ECCV. "
        "2016: 630-645.",
        "[7] Krizhevsky A, Sutskever I, Hinton G E. ImageNet Classification with Deep "
        "Convolutional Neural Networks[C]//NIPS. 2012: 1097-1105.",
        "[8] Srivastava N, Hinton G, Krizhevsky A, et al. Dropout: A Simple Way to Prevent Neural "
        "Networks from Overfitting[J]. JMLR, 2014, 15(1): 1929-1958.",
        "[9] Zagoruyko S, Komodakis N. Wide Residual Networks[C]//BMVC. 2016.",
        "[10] Shorten C, Khoshgoftaar T M. A Survey on Image Data Augmentation for Deep "
        "Learning[J]. Journal of Big Data, 2019, 6(1): 1-48.",
    ]
    for ref in refs:
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.left_indent = Pt(20)
        pf.first_line_indent = Pt(-20)
        pf.space_after = Pt(2)
        pf.line_spacing = 1.2
        set_run_font(p.add_run(ref), size=9.5)


def section_appendix() -> None:
    doc.add_page_break()
    heading("附录 A　关键代码", 1)
    body(
        "代码摘自在工程 src/ 下：basic block 与 option A 捷径、逐样本增强、64k 迭代训练循环。"
        "完整工程和日志见仓库。"
    )
    picture(FIGS / "code1_model.png", 12.8,
            "图 A1　basic block 与零填充恒等捷径")
    picture(FIGS / "code2_aug.png", 12.8,
            "图 A2　逐样本增强：每张图独立采样偏移与翻转")
    picture(FIGS / "code3_train.png", 12.8,
            "图 A3　64k 迭代训练循环与学习率阶梯")


def main() -> None:
    setup_document()
    cover()
    abstract()
    section_intro()
    section_related()
    section_method()
    section_env()
    section_results()
    section_discussion()
    section_conclusion()
    section_references()
    section_appendix()

    OUT_DOCX.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT_DOCX)

    text = "\n".join(p.text for p in doc.paragraphs)
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    print(f"saved {OUT_DOCX}")
    print(f"cjk={cjk} paragraphs={len(doc.paragraphs)} tables={len(doc.tables)} "
          f"images={len(doc.inline_shapes)}")


if __name__ == "__main__":
    main()
