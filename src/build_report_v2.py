"""Build the new course report (paper reproduction) as a styled DOCX."""
from __future__ import annotations

import json
import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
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
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

BODY_FONT = "宋体"
HEAD_FONT = "黑体"
LATIN_FONT = "Times New Roman"

doc = Document()


# --------------------------------------------------------------------------- #
# page setup
# --------------------------------------------------------------------------- #
def setup_document() -> None:
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.4)
    sec.bottom_margin = Cm(2.2)
    sec.left_margin = Cm(2.6)
    sec.right_margin = Cm(2.6)
    sec.different_first_page_header_footer = True

    style = doc.styles["Normal"]
    style.font.name = LATIN_FONT
    style.font.size = Pt(11.5)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), BODY_FONT)
    style.paragraph_format.line_spacing = 1.5
    style.paragraph_format.space_after = Pt(0)

    # footer page number
    footer = sec.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("第 ")
    set_run_font(run, size=9, color=LIGHT_GRAY, east=BODY_FONT)
    _add_field(p, "PAGE")
    run = p.add_run(" 页")
    set_run_font(run, size=9, color=LIGHT_GRAY, east=BODY_FONT)


def _add_field(paragraph, field: str) -> None:
    run = paragraph.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" {field} "
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    txt = OxmlElement("w:t")
    txt.text = "1"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_sep)
    run._r.append(txt)
    run._r.append(fld_end)


# --------------------------------------------------------------------------- #
# text helpers
# --------------------------------------------------------------------------- #
def set_run_font(run, size=11.5, bold=False, color=None, latin=LATIN_FONT,
                 east=BODY_FONT, italic=False):
    run.font.name = latin
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), east)
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    if color is not None:
        run.font.color.rgb = color


def add_rich(paragraph, text, size=11.5, bold=False, color=None, east=BODY_FONT):
    for i, part in enumerate(text.split("**")):
        if not part:
            continue
        run = paragraph.add_run(part)
        set_run_font(run, size=size, bold=bold or (i % 2 == 1), color=color, east=east)


def body(text, indent=True, size=11.5, space_before=0, space_after=0,
         line_spacing=1.5, align=WD_ALIGN_PARAGRAPH.JUSTIFY):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.alignment = align
    if indent:
        pf.first_line_indent = Pt(size * 2)
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.line_spacing = line_spacing
    add_rich(p, text, size=size)
    return p


def heading(text, level=1):
    p = doc.add_paragraph(style=f"Heading {level}")
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    if level == 1:
        set_run_font(run, size=15.5, bold=True, color=NAVY, east=HEAD_FONT)
        p.paragraph_format.space_before = Pt(14)
        p.paragraph_format.space_after = Pt(6)
    elif level == 2:
        set_run_font(run, size=12.5, bold=True, color=NAVY, east=HEAD_FONT)
        p.paragraph_format.space_before = Pt(9)
        p.paragraph_format.space_after = Pt(3)
    else:
        set_run_font(run, size=11.5, bold=True, color=RGBColor(0x33, 0x33, 0x33), east=HEAD_FONT)
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(2)
    return p


def caption(text):
    p = doc.add_paragraph()
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(9)
    run = p.add_run(text)
    set_run_font(run, size=9, color=GRAY, east=BODY_FONT)


def picture(path, width_cm, caption_text=None):
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(path)
    p = doc.add_paragraph()
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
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
    pf.space_before = Pt(4)
    pf.space_after = Pt(4)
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
    run2 = p.add_run(f"    ({number})")
    set_run_font(run2, size=10.5)


def shade(cell, hex_color: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def add_table(headers, rows, widths=None, font_size=9.5, header_fill="E8EEF7"):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True

    hdr = table.rows[0].cells
    for i, h in enumerate(headers):
        hdr[i].text = ""
        p = hdr[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(h)
        set_run_font(run, size=font_size, bold=True, east=HEAD_FONT)
        shade(hdr[i], header_fill)

    for row in rows:
        cells = table.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(str(val))
            set_run_font(run, size=font_size)

    if widths:
        for i, w in enumerate(widths):
            for row in table.rows:
                row.cells[i].width = Cm(w)
    return table


# --------------------------------------------------------------------------- #
# data loading
# --------------------------------------------------------------------------- #
def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


SUM = {n: load_json(REPRO / n / "summary.json")
       for n in ("resnet20", "resnet32", "resnet56", "plain20", "plain56")}
ANA = load_json(REPRO / "analysis.json")
PAPER = {"resnet20": 8.75, "resnet32": 7.51, "resnet56": 6.97}


# --------------------------------------------------------------------------- #
# cover + abstract
# --------------------------------------------------------------------------- #
def cover() -> None:
    for _ in range(3):
        doc.add_paragraph()

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("2026—2027 学年第一学期")
    set_run_font(run, size=13, color=GRAY, east=HEAD_FONT)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("《深度学习》课程期中作业")
    set_run_font(run, size=13, color=GRAY, east=HEAD_FONT)
    p.paragraph_format.space_after = Pt(40)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("基于残差学习的 CIFAR-10 图像分类复现研究")
    set_run_font(run, size=22, bold=True, color=NAVY, east=HEAD_FONT)
    p.paragraph_format.space_after = Pt(6)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("—— 从退化现象到 ResNet-20/32/56 的实证")
    set_run_font(run, size=14, color=GRAY, east=HEAD_FONT)
    p.paragraph_format.space_after = Pt(10)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("DATA  ·  MODEL  ·  LOSS  ·  HYPERPARAMETERS")
    set_run_font(run, size=10.5, color=BLUE_GRAY(), east=BODY_FONT)

    for _ in range(5):
        doc.add_paragraph()

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("班级：03 班　　学号：24050736　　姓名：倪宇臣")
    set_run_font(run, size=12, color=GRAY, east=HEAD_FONT)
    p.paragraph_format.space_after = Pt(6)

    for text in ("提交邮箱：1285569362@qq.com",
                 "代码、训练日志与全部图表随报告一并提交"):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(text)
        set_run_font(run, size=10.5, color=GRAY, east=BODY_FONT)

    doc.add_page_break()


def BLUE_GRAY():
    return RGBColor(0x2F, 0x6D, 0xB3)


def abstract() -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("摘　要")
    set_run_font(run, size=15, bold=True, color=NAVY, east=HEAD_FONT)
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(8)

    body(
        "残差网络（ResNet）通过恒等捷径把“学习目标映射”改写为“学习残差映射”，"
        "使极深网络可以稳定训练，并成为后续视觉模型的通用骨干。本文以 He 等人 2016 年"
        "CVPR 论文第 4.2 节的 CIFAR-10 实验为对象，做了一次尽量严格的复现：数据使用官方"
        "50,000 张训练图像与 10,000 张测试图像，输入逐像素减去训练集均值，训练时对每张图"
        "独立做“补 4 像素—随机裁剪 32×32—随机水平翻转”；模型采用深度为 6n+2 的 CIFAR 版"
        "ResNet（通道数 16/32/64，option A 零填充恒等捷径），以交叉熵为损失，SGD（momentum "
        "0.9、weight decay 1e-4、batch 128、初始学习率 0.1）训练 64k 次迭代，并在 32k 与 48k "
        "次迭代处把学习率除以 10。",
        indent=True,
    )
    body(
        "在单张 NVIDIA GeForce RTX 5070 Laptop GPU 上，ResNet-20/32/56 的测试误差分别为 "
        f"{SUM['resnet20']['test_err']:.2f}%、{SUM['resnet32']['test_err']:.2f}% 与 "
        f"{SUM['resnet56']['test_err']:.2f}%，与论文 Table 6 的 8.75%/7.51%/6.97% 平均相差 "
        "0.45 个百分点；深度增加带来的收益（20→56 层误差下降 1.10 个百分点）得到复现。"
        "作为对照，去掉捷径的 plain-20 与 plain-56 分别为 "
        f"{SUM['plain20']['test_err']:.2f}% 与 {SUM['plain56']['test_err']:.2f}%，"
        "同深度下 plain-56 比 ResNet-56 差 7.73 个百分点，且其训练损失长期停在 0.33 附近，"
        "直接复现了论文指出的“退化不是过拟合、而是优化变难”这一核心现象。"
        "复现过程中还定位到一个容易被忽视的实现缺陷：torchvision v2 的 RandomCrop 在批张量上"
        "会让整个 batch 共享同一个裁剪位置，等价于把增强多样性缩小到 1/128；改为逐样本增强后，"
        "ResNet-56 的测试误差从 8.81% 降到 7.31%。本文最后给出混淆矩阵、逐类指标、t-SNE 特征"
        "可视化与高置信度错误样本分析，并讨论单卡 batch 128 与论文双卡各 64 的差异、单次运行"
        "方差等复现边界。",
        indent=True,
    )

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    run = p.add_run("关键词：")
    set_run_font(run, size=11.5, bold=True, east=HEAD_FONT)
    run = p.add_run("残差网络；CIFAR-10；退化问题；论文复现；数据增强；批归一化")
    set_run_font(run, size=11.5)

    p = doc.add_paragraph()
    run = p.add_run("中图分类号：TP391.41　　　文献标识码：A")
    set_run_font(run, size=10, color=GRAY)


# --------------------------------------------------------------------------- #
# sections
# --------------------------------------------------------------------------- #
def section_intro() -> None:
    heading("1　引言", 1)
    body(
        "过去十余年，卷积神经网络（CNN）凭借局部连接、权值共享与层次化特征，成为图像分类的"
        "主流方法。VGG 把 3×3 卷积堆到 19 层，证明“深度”本身是提升表示能力的关键[2]；"
        "批归一化（Batch Normalization, BN）通过标准化每层激活，让几十层的网络可以用较大的"
        "学习率稳定训练[3]。但当网络继续加深时，一个反直觉的现象出现了：训练误差不降反升。"
        "这不是过拟合——更深网络的训练误差本身就高于更浅的网络；也不是梯度消失——带 BN 的"
        "网络前向与反向信号都处于健康量级。He 等人把这一现象称为**退化问题（degradation）**，"
        "并用残差学习给出解释与解法：与其让若干层直接拟合目标映射 H(x)，不如让它们拟合残差 "
        "F(x)=H(x)−x，再由恒等捷径把输入加回输出[1]。",
    )
    body(
        "ResNet 之后，残差连接几乎成为深度网络的默认构件，但“论文数字能不能被独立复现”仍是"
        "一个值得认真对待的问题。深度学习的实验结果对实现细节高度敏感：输入是否减均值、"
        "数据增强是逐样本还是逐批、BN 的批大小、学习率衰减的位置、随机种子，都会让最终误差"
        "移动零点几个甚至一个百分点。论文往往只报告最终数字，而这些工程细节散落在代码与"
        "实验习惯里。对初学者而言，复现一篇经典论文，比从头设计一个网络更能暴露“看起来懂了、"
        "其实没懂”的地方。",
    )
    body(
        "本文选择 He 等人 2016 年 CVPR 论文的 CIFAR-10 实验作为复现对象，原因有三：其一，"
        "该实验的协议写得足够具体（网络深度、通道数、迭代数、学习率衰减点、增强方式都有明确"
        "描述），适合逐条对照；其二，CIFAR-10 规模适中，单张消费级显卡即可完成多组训练；"
        "其三，论文用 plain 网络与 residual 网络的对照揭示退化现象，这一结论是否成立，可以"
        "通过复现直接检验。",
    )
    body(
        "围绕这一目标，本文完成了以下工作：（1）按论文第 4.2 节实现 CIFAR 版 ResNet，"
        "深度 6n+2、三段通道 16/32/64、option A 零填充恒等捷径，参数量与论文 Table 6 完全一致；"
        "（2）严格复现 50k/10k 划分、逐像素均值、补 4 像素随机裁剪与水平翻转、64k 迭代、"
        "32k/48k 学习率衰减的完整协议，得到 ResNet-20/32/56 的测试误差；"
        "（3）训练 plain-20 与 plain-56 作为对照，复现论文 Fig. 1/Fig. 6 的退化现象；"
        "（4）在复现过程中定位并量化了一个数据增强实现缺陷，通过消融说明其影响；"
        "（5）给出混淆矩阵、逐类指标、t-SNE 与错误样本分析，并讨论与论文的差异来源。",
    )
    body(
        "全文共七节：第 2 节回顾卷积网络、批归一化与残差学习；第 3 节给出 DATA、MODEL、LOSS "
        "与超参数的完整定义；第 4 节说明实验设备与框架；第 5 节展示实验结果并分析；第 6 节讨论"
        "复现的可信度与局限；第 7 节总结。",
    )


def section_related() -> None:
    heading("2　相关理论", 1)

    heading("2.1　卷积网络与批归一化", 2)
    body(
        "卷积层在局部感受野上做加权求和，并通过权值共享大幅减少参数；多个卷积层堆叠后，网络"
        "从边缘、颜色等低层特征逐步组合出部件与语义区域。卷积之后通常接 BN：对一个 mini-batch "
        "内同一通道的激活做标准化，再学习缩放与平移参数。BN 让每层的输入分布保持稳定，允许"
        "更大的学习率，也降低了初始化对训练的影响[3]。在分类网络中，全局平均池化（GAP）把每个"
        "通道压缩成一个标量，替代大规模全连接层，既减少参数也降低过拟合风险。",
    )
    body(
        "对 32×32 的 CIFAR-10 图像，若直接套用面向 224×224 输入的标准 ResNet，第一层 7×7 步长 2 "
        "卷积加最大池化会把特征图迅速降到 8×8，丢失过多空间细节。因此 CIFAR 版 ResNet 改用"
        "3×3、步长 1 的 stem，让第一阶段保持 32×32，再由后两个阶段下采样到 16×16 与 8×8，"
        "这也是论文第 4.2 节采用的方案[1]。",
    )

    heading("2.2　残差学习与退化问题", 2)
    body(
        "设若干堆叠层要拟合的目标映射为 H(x)。残差学习不让这些层直接拟合 H(x)，而是拟合"
        "残差 F(x)=H(x)−x，原映射变为 F(x)+x，由捷径连接实现：",
    )
    formula("y = F(x, {W_{i}}) + x", "2-1")
    body(
        "当恒等映射最优时，网络只需把残差分支的权重压向零，比用非线性层从头拟合恒等映射容易"
        "得多；捷径同时为梯度提供了一条直接回传的通路，使极深网络可以稳定优化。若输入输出"
        "维度不一致（通道数变化或空间下采样），需要让捷径做维度匹配。论文给出两种方案："
        "option A 用零填充的恒等映射，不引入额外参数；option B 用 1×1 卷积做投影。"
        "CIFAR-10 实验中论文采用 option A[1]，本文同样如此。",
    )
    body(
        "CIFAR 版 ResNet 的深度为 6n+2：stem 一层 3×3 卷积，三个 stage 各 n 个 basic block"
        "（每个 block 含两层 3×3 卷积），最后接 GAP 与 10 路全连接。n=3/5/9/18 分别对应 "
        "ResNet-20/32/56/110。每个 stage 的第一个 block 用步长 2 的卷积做下采样，同时把通道数"
        "翻倍，捷径相应做 stride 2 的零填充恒等映射。",
    )

    heading("2.3　CIFAR-10 上的训练技巧", 2)
    body(
        "论文的 CIFAR 实验刻意保持简单：不做 dropout，不刻意堆叠正则化，只依赖 BN、He 初始化、"
        "weight decay 与两种基础增强（随机裁剪与水平翻转）。训练用 SGD，momentum 0.9，"
        "weight decay 1e-4，batch size 128，初始学习率 0.1，在第 32k 与 48k 次迭代处除以 10，"
        "共 64k 次迭代。输入为 32×32 图像逐像素减去训练集均值图像；增强时先在四周补 4 像素零，"
        "再随机裁出 32×32，并以 0.5 概率水平翻转；测试只使用原始 32×32 单视图[1]。"
        "这套“简单协议”正是复现的难点所在——每一步都不复杂，但顺序、粒度、坐标系只要有一处"
        "与论文不同，结果就会偏。",
    )


def section_method() -> None:
    heading("3　方法", 1)

    heading("3.1　数据（DATA）", 2)
    body(
        "实验使用 CIFAR-10[4]：60,000 张 32×32 彩色图像，10 个类别（飞机、汽车、鸟、猫、鹿、"
        "狗、青蛙、马、船、卡车），官方划分为 50,000 张训练图像与 10,000 张测试图像，每类"
        "5,000/1,000 张，类别完全均衡。本文严格使用官方划分：全部 50k 训练图像参与训练，"
        "10k 测试图像只在最终评估时使用，不做验证集挑选，也不接触测试标签做模型选择。",
    )
    body(
        "预处理遵循论文描述：先把像素值缩放到 [0,1]，再**逐像素**减去训练集均值图像"
        "（对 50,000 张训练图按位置求平均，得到 3×32×32 的均值图）。注意这里减的是“均值图像”"
        "而不是每通道一个标量，且必须在裁剪之前完成——若先裁剪再减原图坐标下的均值图，裁剪"
        "位移会让均值图与图像内容错位，相当于给每张图叠加一个随机的低频偏置。",
    )
    body(
        "训练增强由三步组成：四周补 4 像素零、随机裁出 32×32、以 0.5 概率水平翻转。关键在"
        "“逐样本”：同一个 batch 内每张图独立采样裁剪偏移与翻转决定。本文用向量化 gather 实现"
        "（每批约 0.6 ms），既保证多样性，又不成为训练瓶颈。测试时不做任何增强，直接把"
        "原始 32×32 图像减均值后送入网络。数据样例与增强效果见图 1、图 2。",
    )
    picture(FIGS / "fig_samples.png", 14.6,
            "图 1　CIFAR-10 测试集每类一张示例（32×32）")
    picture(FIGS / "fig_aug.png", 15.2,
            "图 2　逐样本增强示例：同一张图 7 次独立采样（补 4 像素、随机裁剪、随机翻转）")

    heading("3.2　模型（MODEL）", 2)
    body(
        "模型为 CIFAR 版 ResNet：第一层 3×3 卷积、16 个通道，接 BN 与 ReLU；随后三个 stage，"
        "每个 stage 由 n 个 basic block 组成，通道数分别为 16、32、64，stage 之间用步长 2 的"
        "卷积下采样并把通道翻倍；最后是全局平均池化与 10 路全连接。每个 basic block 为"
        "“3×3 卷积—BN—ReLU—3×3 卷积—BN—加捷径—ReLU”，捷径在维度匹配时为恒等映射，"
        "维度变化时为 stride 2 的零填充恒等映射（option A）。",
    )
    formula("y = ReLU( BN(W_{2}·ReLU(BN(W_{1}x))) + S(x) )", "3-1")
    body(
        "其中 S(x) 为捷径：同维度时 S(x)=x；跨 stage 时先按步长 2 抽取再在通道维两侧补零。"
        "所有权重用 He 初始化（fan_in 的 Kaiming 正态），卷积不带偏置，BN 的缩放初始化为 1、"
        "平移初始化为 0。n=3/5/9 分别得到 ResNet-20/32/56，参数量为 0.27M/0.46M/0.85M，"
        "与论文 Table 6 完全一致；作为对照的 plain 网络去掉捷径，其余结构、参数量完全相同。",
    )

    heading("3.3　损失（LOSS）", 2)
    body(
        "分类损失为交叉熵。设第 i 个样本的标签为 yᵢ，网络输出的 logits 经 softmax 得到 "
        "pᵢ,c，则",
    )
    formula("L_{CE} = −(1/N) Σ_{i} log p_{i,y}", "3-2")
    body(
        "优化目标在交叉熵之外加入 L2 正则（weight decay），总损失为",
    )
    formula("L = L_{CE} + (λ/2)‖W‖²", "3-3")
    body(
        "其中 λ=1e-4。参数更新使用带动量的 SGD：",
    )
    formula("v ← μv + ∇L(θ);   θ ← θ − ηv", "3-4")
    body(
        "μ=0.9，η 为当前学习率。本文不使用 dropout，也不使用标签平滑——这两项都不是论文 "
        "CIFAR 实验的组成部分，加入它们会改变对照的含义。",
    )

    heading("3.4　超参数与训练流程", 2)
    body(
        "完整超参数见表 1。训练共 64k 次迭代，batch size 128，即约 164 个 epoch；学习率在 "
        "第 32k 与 48k 次迭代处各除以 10，从 0.1 降到 0.01 再降到 0.001。每 500 次迭代在测试集"
        "上评估一次并记录训练损失，用于绘制曲线；每 500 次迭代保存一次断点，便于中断后续跑。",
    )
    add_table(
        ["项目", "设置", "项目", "设置"],
        [["数据集", "CIFAR-10（50k/10k）", "优化器", "SGD + momentum 0.9"],
         ["输入", "32×32，减逐像素均值", "weight decay", "1e-4"],
         ["增强", "补 4 像素 + 随机裁剪 + 水平翻转", "batch size", "128"],
         ["模型", "CIFAR ResNet-20/32/56", "初始学习率", "0.1"],
         ["捷径", "option A（零填充恒等）", "学习率衰减", "32k/48k 处 ×0.1"],
         ["初始化", "He 初始化（fan_in）", "总迭代数", "64,000"],
         ["损失", "交叉熵 + L2 正则", "随机种子", "2026"],
         ["dropout", "不使用", "测试", "单视图 32×32"]],
        widths=[3.6, 5.4, 3.4, 5.0], font_size=9,
    )
    caption("表 1　复现实验的超参数设置")


def section_env() -> None:
    heading("4　实验设备与框架", 1)
    heading("4.1　硬件环境", 2)
    body(
        "全部训练与测试在一台笔记本电脑上完成：NVIDIA GeForce RTX 5070 Laptop GPU（8 GB 显存，"
        "驱动 572.94）、Intel Core i9-14900HX（24 核 32 线程）、32 GB 内存，操作系统为 "
        "Windows 10（10.0.26300）。笔记本 GPU 受 100 W 左右的功耗墙限制，长时间训练时 SM 频率"
        "约 2.4–2.6 GHz；这会影响训练时长，但不影响数值结果。",
    )

    heading("4.2　软件框架与实现", 2)
    body(
        "软件栈为 Python 3.10.8、PyTorch 2.11.0+cu128、torchvision 0.26.0、CUDA 12.8、"
        "cuDNN 9.19，绘图使用 matplotlib 3.10，特征降维使用 scikit-learn 1.7。训练脚本把 50k "
        "训练图像以 uint8 常驻显存（约 150 MB），每个 batch 取出后再转 float 并减均值，"
        "随后做逐样本增强；测试集同样常驻显存，每 500 次迭代评估一次。这样做的目的是避开"
        "CPU/PIL 数据加载瓶颈——对 32×32 的小图，数据管线往往比前向反向更耗时。",
    )
    body(
        "整个工程不依赖任何论文作者的代码，模型、训练、评估、绘图均为独立实现；每个配置保存"
        "config.json（完整超参数）、history.csv（每 500 次迭代的训练损失与测试误差）、"
        "final.pt（最终权重）与 summary.json（最终误差、耗时），并用独立的 verify_repro.py "
        "从权重重新计算测试误差，确保“日志里的数字”与“保存的模型”一致。",
    )

    heading("4.3　训练成本", 2)
    body(
        "在独占 GPU 的情况下，ResNet-20 完成 64k 次迭代约需 17 分钟，ResNet-32 约 25 分钟，"
        "ResNet-56 约 70–100 分钟；若多个模型并行训练，受功耗墙与显存带宽共享影响，单个模型的"
        "耗时会长到 100 分钟以上。本文的五个配置合计训练约 6 小时（含两次因断电中断后的续跑）。"
        "每次评估在 10k 测试集上做一次前向，约 0.3 秒，相对训练可忽略。",
    )


def section_results() -> None:
    heading("5　实验结果", 1)

    heading("5.1　训练曲线", 2)
    body(
        "图 3 给出五个配置的训练损失与测试误差随迭代的变化，横轴为迭代次数，两条竖虚线标出"
        "学习率衰减的位置。可以看到三个典型特征：第一，学习率为 0.1 的阶段测试误差在 13%–22% "
        "之间明显抖动，这是大学习率下模型在极小值附近来回跳动的正常表现；第二，第 32k 次迭代"
        "学习率降到 0.01 后，所有曲线出现一次陡降，ResNet-56 从约 12% 直接落到 9% 附近；"
        "第三，第 48k 次迭代再降到 0.001 后曲线趋于平稳，最终误差在 7%–10% 之间。"
        "训练损失则一路单调下降，ResNet 系列最终降到 0.01 以下，plain-56 却停在 0.33 左右——"
        "这一对比是理解退化现象的关键。",
    )
    picture(REPRO / "fig_repro_curves.png", 15.2,
            "图 3　五个配置的训练损失（左）与测试误差（右），对应论文 Fig. 6")

    heading("5.2　与论文 Table 6 的对比", 2)
    body(
        "表 2 把本次复现的测试误差与论文 Table 6 并列。三个 ResNet 的平均绝对偏差为 0.45 个"
        "百分点：ResNet-20 比论文低 0.34，ResNet-56 高 0.34，ResNet-32 高 0.66。考虑到本文是"
        "单次运行、单卡 batch 128（论文为双卡各 64），这个量级属于合理范围。更重要的是趋势："
        "论文中 20→32→56 层的误差单调下降（8.75→7.51→6.97），本文同样单调下降"
        "（8.41→8.17→7.31），深度带来的收益被复现出来。",
    )
    rows = []
    for key, label in (("resnet20", "ResNet-20"), ("resnet32", "ResNet-32"),
                       ("resnet56", "ResNet-56")):
        err = SUM[key]["test_err"]
        rows.append([label, f"{SUM[key]['params']/1e6:.2f} M", f"{PAPER[key]:.2f}%",
                     f"{err:.2f}%", f"{err - PAPER[key]:+.2f}"])
    add_table(["模型", "参数量", "论文 Table 6", "本次复现", "差值"], rows,
              widths=[4.2, 3.4, 3.8, 3.8, 2.8], font_size=9.5)
    caption("表 2　ResNet-20/32/56 的测试误差：论文与复现对比")

    picture(REPRO / "fig_repro_compare.png", 12.6,
            "图 4　三个 ResNet 的测试误差对比（蓝色为复现，橙色为论文）")

    heading("5.3　退化现象：plain 与 residual 的对照", 2)
    body(
        "表 3 给出同深度 plain 网络与 ResNet 的对比。plain-20 的测试误差为 "
        f"{SUM['plain20']['test_err']:.2f}%，加深到 56 层后反而升到 "
        f"{SUM['plain56']['test_err']:.2f}%，相差 5.10 个百分点；而 ResNet 从 20 层加深到 56 层"
        f"时，误差从 {SUM['resnet20']['test_err']:.2f}% 降到 {SUM['resnet56']['test_err']:.2f}%。"
        "同深度比较更直观：plain-56 比 ResNet-56 差 7.73 个百分点，两者参数量完全相同，"
        "唯一区别就是那一条恒等捷径。",
    )
    body(
        "为什么会这样？看训练损失就能排除过拟合：plain-56 的训练损失在 64k 次迭代后仍停留在 "
        "0.33 左右，说明它连训练集都没有拟合好；ResNet-56 的训练损失则一路降到 0.007，"
        "测试误差同步下降到 7.31%。也就是说，加深 plain 网络带来的不是“记住了训练集”，而是"
        "“优化不动了”——这正是论文所说的退化问题。捷径把优化目标从 H(x) 改写成 F(x)+x，"
        "让深层网络至少可以退化为浅层网络的恒等叠加；没有捷径时，优化器找不到这条“保底”路径，"
        "深度越深越难训。",
    )
    add_table(
        ["模型", "深度", "参数量", "测试误差", "训练损失（末）"],
        [["Plain-20", "20", "0.27 M", f"{SUM['plain20']['test_err']:.2f}%", "0.034"],
         ["Plain-56", "56", "0.85 M", f"{SUM['plain56']['test_err']:.2f}%", "0.332"],
         ["ResNet-20", "20", "0.27 M", f"{SUM['resnet20']['test_err']:.2f}%", "0.020"],
         ["ResNet-56", "56", "0.85 M", f"{SUM['resnet56']['test_err']:.2f}%", "0.007"]],
        widths=[3.8, 2.2, 3.2, 3.4, 4.2], font_size=9.5,
    )
    caption("表 3　plain 与 residual 的同深度对照（训练损失取最后一次记录）")

    heading("5.4　消融：整批增强与逐样本增强", 2)
    body(
        "复现过程并非一次成功。第一版实现把整个 batch 的 [B,3,32,32] 张量直接交给 "
        "torchvision v2 的 RandomCrop 与 RandomHorizontalFlip。表面上没有问题，实测却发现同一"
        "batch 的 128 张图拿到了**完全相同的裁剪偏移与翻转决定**——等价于每批只做了一次增强，"
        "多样性只有论文的 1/128。用单像素探针可以清楚地看到这一点：8 张图裁剪后的亮点位移"
        "完全一致；改成逐样本 gather 后，8 张图的偏移各不相同。",
    )
    body(
        "表 4 给出修复前后的对比。ResNet-56 从 8.81% 降到 7.31%，plain-56 从 16.99% 降到 "
        "15.04%，ResNet-20 从 8.66% 降到 8.41%。深层网络的收益最大，原因不难理解：增强多样性"
        "不足时，模型更容易记住训练集（第一版 ResNet-56 的训练损失压到 0.007 以下），而深层"
        "网络的记忆能力更强，受害也更深。这个消融说明，复现论文时“增强是否逐样本”不是实现"
        "细节，而是会改变结论的实验变量。",
    )
    add_table(
        ["配置", "整批共享增强", "逐样本增强", "变化"],
        [["ResNet-20", "8.66%", f"{SUM['resnet20']['test_err']:.2f}%", "−0.25"],
         ["ResNet-56", "8.81%", f"{SUM['resnet56']['test_err']:.2f}%", "−1.50"],
         ["Plain-56", "16.99%", f"{SUM['plain56']['test_err']:.2f}%", "−1.95"]],
        widths=[4.4, 4.2, 4.2, 3.2], font_size=9.5,
    )
    caption("表 4　数据增强实现方式对测试误差的影响（同一协议、同一种子）")

    heading("5.5　分类结果的可视化分析", 2)
    body(
        "图 5 是 ResNet-56 在 10,000 张测试图上的混淆矩阵。对角线元素大多在 850–970 之间，"
        "说明绝大多数样本被正确分类；最大的混淆发生在猫与狗（猫→狗 70 张、狗→猫 75 张），"
        "其次是鸟与飞机/鹿、汽车与卡车。这与 CIFAR-10 的类间相似性一致：猫和狗在 32×32 的"
        "分辨率下都呈现“毛茸茸的四足动物”外观，颜色与纹理线索高度重叠；飞机与鸟都有“天空背景"
        "+ 细长主体”的构图。",
    )
    picture(FIGS / "fig_confusion.png", 11.8,
            "图 5　ResNet-56 的混淆矩阵（计数，测试集 10,000 张）")

    body(
        "图 6 把混淆矩阵拆成逐类的精确率、召回率与 F1。表现最差的三类是猫（F1≈0.85）、"
        "狗（0.88）与鸟（0.91），最好的三类是青蛙、船与马（F1 均超过 0.95）。猫的精确率与"
        "召回率同时偏低，说明模型既容易把别的类判成猫，也容易把猫判成狗；这与混淆矩阵中"
        "猫狗互错最多的现象互相印证。",
    )
    picture(FIGS / "fig_perclass.png", 14.6,
            "图 6　ResNet-56 的逐类 Precision / Recall / F1")
    body(
        "逐类指标也揭示了“类别难度”的差异：汽车、卡车、船这类具有刚性形状与稳定背景的类别"
        "更容易；猫、狗、鸟这类姿态多变、类内差异大的类别更难。这一排序与论文以及后续大量"
        "CIFAR-10 工作报告的规律一致，说明模型学到的不是数据集特有的偏见。",
    )

    per_class = ANA["per_class"]
    order = ["airplane", "automobile", "bird", "cat", "deer", "dog", "frog", "horse", "ship", "truck"]
    zh = {"airplane": "飞机", "automobile": "汽车", "bird": "鸟", "cat": "猫", "deer": "鹿",
          "dog": "狗", "frog": "青蛙", "horse": "马", "ship": "船", "truck": "卡车"}
    rows = [[f"{zh[c]}（{c}）", f"{per_class[c]['precision']:.3f}",
             f"{per_class[c]['recall']:.3f}", f"{per_class[c]['f1']:.3f}"] for c in order]
    add_table(["类别", "Precision", "Recall", "F1"], rows,
              widths=[5.4, 3.6, 3.4, 3.2], font_size=9)
    caption("表 5　ResNet-56 的逐类指标（测试集，宏平均 F1 = %.4f）" % ANA["macro_f1"])

    body(
        "图 7 用 t-SNE 把 ResNet-56 与 plain-56 的 64 维全局平均池化特征降到二维。ResNet-56 "
        "的十个类别形成清晰、边界较紧的簇，簇间几乎没有重叠；plain-56 的簇则明显松散，"
        "猫/狗、鸟/鹿、汽车/卡车等相邻类别互相渗透。特征空间的可分性差异，正好对应两者 7.73 "
        "个百分点的测试误差差距——残差学习不仅让优化更容易，也让学到的表示更有判别力。",
    )
    picture(FIGS / "fig_tsne.png", 15.2,
            "图 7　t-SNE 特征可视化：ResNet-56（左）与 plain-56（右）")

    body(
        "图 8 展示 ResNet-56 置信度最高的 12 个错误样本。这些样本的共同点是：目标只占画面"
        "一小部分、被遮挡或姿态极端，背景（草地、天空、水面）反而提供了误导性线索；部分样本"
        "连人眼也难以判断。模型给出 0.9 以上的置信度却判错，说明它依赖了训练分布中的伪相关，"
        "而不是稳定的形状语义。这类样本是后续用更强增强、CutMix 或更大分辨率改进的主要目标。",
    )
    picture(FIGS / "fig_errors.png", 14.8,
            "图 8　ResNet-56 置信度最高的 12 个错误样本（标题为真实/预测类别与置信度）")

    heading("5.6　方差与差异来源", 2)
    body(
        "ResNet-32 前后训练过三次：第一版（整批增强）7.79%，一次因断电中断后续跑得到 8.51%，"
        "完整重跑得到 8.17%。三次的极差为 0.72 个百分点，说明单次运行的波动不可忽略。"
        "本文表格统一采用完整跑完 64k 迭代的那一次。论文对 ResNet-110 报告过 5 次运行的"
        "均值与标准差（6.61±0.16），也承认单次结果存在抖动；对 20/32/56 层，论文只报告了"
        "单次数字，因此复现出现 0.3–0.7 个百分点的偏差属于正常范围。",
    )
    body(
        "另一个系统性差异来自 batch 的组成方式。论文在两张 GPU 上各放 64 张图，BN 的统计量"
        "按 64 计算；本文单卡 batch 128，BN 统计量按 128 计算。更大的批让 BN 的均值方差估计"
        "更稳，但也改变了梯度的噪声结构，对深层网络的影响略大。此外，本文没有做论文用于确定"
        "迭代数的 45k/5k 验证集划分，而是直接固定 64k 次迭代，最终模型仍在 50k 全量训练集上"
        "训练，与论文的评估口径一致。",
    )


def section_discussion() -> None:
    heading("6　讨论", 1)
    body(
        "从结果看，这次复现是“大体成功、局部有偏差”。三个 ResNet 的误差与论文平均相差 0.45 "
        "个百分点，深度趋势与退化现象都复现了；ResNet-32 偏高 0.66 个百分点，是五个数字里"
        "最不理想的一个。把三次 ResNet-32 的结果放在一起看，7.79/8.51/8.17 的分布说明它更可能"
        "落在 8% 附近，而论文的 7.51% 是作者那一次运行的结果。若要更严格地比较，应当对每个"
        "配置跑 3–5 个种子并报告均值±标准差，这也是本文最大的局限。",
    )
    body(
        "第二个局限是硬件。单卡 batch 128 与论文双卡各 64 在数学上不等价：前者一次前向更新一次"
        "参数，后者两张卡各算一半梯度再同步，BN 统计量的样本数也不同。要完全对齐，需要在"
        "双卡环境复现，或在单卡上模拟 64 的 BN 批大小。第三，本文只复现了 CIFAR-10 的 20/32/56 "
        "层，没有覆盖论文的 44/110/1202 层；110 层需要更长的训练时间，1202 层则超出 8 GB 显存。",
    )
    body(
        "尽管有这些边界，复现仍然带来了两个在课堂上学不到的教训。其一，**论文里一句“随机裁剪”"
        "背后有粒度问题**：逐样本、逐批、还是整 epoch 共享同一个裁剪，效果完全不同；"
        "torchvision 的批处理 API 看起来“自动”，实际行为必须用探针验证。其二，**训练损失是"
        "判断退化问题的关键证据**：只看测试误差，plain-56 变差可以被误读为过拟合；看到训练"
        "损失停在 0.33，才能确认是优化失败。这两个教训比多背几个网络结构更有价值。",
    )


def section_conclusion() -> None:
    heading("7　结论", 1)
    body(
        "本文按 He 等人 2016 年论文第 4.2 节的协议，在 CIFAR-10 上复现了 ResNet-20/32/56 与"
        "对应的 plain 网络。主要结论如下：",
    )
    body(
        "（1）复现结果与论文高度接近。ResNet-20/32/56 的测试误差为 "
        f"{SUM['resnet20']['test_err']:.2f}%/{SUM['resnet32']['test_err']:.2f}%/"
        f"{SUM['resnet56']['test_err']:.2f}%，论文为 8.75%/7.51%/6.97%，平均绝对偏差 0.45 "
        "个百分点；深度增加带来的收益被完整复现。",
    )
    body(
        "（2）退化现象得到直接验证。plain-56 的测试误差 15.04%，比同深度 ResNet-56 差 7.73 "
        "个百分点，且训练损失停在 0.33 无法下降；ResNet-56 则降到 0.007。这说明加深 plain "
        "网络的困难来自优化，而不是过拟合，与论文的核心论断一致。",
    )
    body(
        "（3）实现细节会显著改变结论。把“整批共享裁剪”改为“逐样本裁剪”后，ResNet-56 的"
        "误差从 8.81% 降到 7.31%，降幅 1.5 个百分点。复现论文时，数据管线的语义必须逐条核对，"
        "不能假设框架的默认行为与论文一致。",
    )
    body(
        "（4）可视化分析表明模型学到的表示具有清晰的类间结构：混淆集中在猫/狗、鸟/鹿等视觉"
        "相似类别，t-SNE 中 ResNet-56 的簇比 plain-56 更紧致，高置信度错误多与遮挡、小目标和"
        "背景误导有关。",
    )
    body(
        "后续工作可以从三个方向推进：对每个配置跑多个随机种子并报告均值±标准差；在双卡环境"
        "复现论文的 BN 批大小；把复现扩展到 ResNet-44/110，并尝试 CutMix、AutoAugment 等更强"
        "增强，观察退化现象与泛化误差的变化。",
    )


def section_references() -> None:
    heading("参考文献", 1)
    refs = [
        "[1] He K, Zhang X, Ren S, Sun J. Deep Residual Learning for Image Recognition[C]"
        "//Proceedings of the IEEE Conference on Computer Vision and Pattern Recognition (CVPR). "
        "2016: 770-778.",
        "[2] Simonyan K, Zisserman A. Very Deep Convolutional Networks for Large-Scale Image "
        "Recognition[C]//International Conference on Learning Representations (ICLR). 2015.",
        "[3] Ioffe S, Szegedy C. Batch Normalization: Accelerating Deep Network Training by "
        "Reducing Internal Covariate Shift[C]//International Conference on Machine Learning (ICML). "
        "2015: 448-456.",
        "[4] Krizhevsky A. Learning Multiple Layers of Features from Tiny Images[R]. Technical "
        "Report, University of Toronto, 2009.",
        "[5] He K, Zhang X, Ren S, Sun J. Delving Deep into Rectifiers: Surpassing Human-Level "
        "Performance on ImageNet Classification[C]//IEEE International Conference on Computer "
        "Vision (ICCV). 2015: 1026-1034.",
        "[6] He K, Zhang X, Ren S, Sun J. Identity Mappings in Deep Residual Networks[C]"
        "//European Conference on Computer Vision (ECCV). 2016: 630-645.",
        "[7] Krizhevsky A, Sutskever I, Hinton G E. ImageNet Classification with Deep Convolutional "
        "Neural Networks[C]//Advances in Neural Information Processing Systems (NIPS). 2012: "
        "1097-1105.",
        "[8] Srivastava N, Hinton G, Krizhevsky A, et al. Dropout: A Simple Way to Prevent Neural "
        "Networks from Overfitting[J]. Journal of Machine Learning Research, 2014, 15(1): "
        "1929-1958.",
        "[9] Zagoruyko S, Komodakis N. Wide Residual Networks[C]//British Machine Vision Conference "
        "(BMVC). 2016.",
        "[10] Shorten C, Khoshgoftaar T M. A Survey on Image Data Augmentation for Deep Learning[J]. "
        "Journal of Big Data, 2019, 6(1): 1-48.",
    ]
    for ref in refs:
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.left_indent = Pt(21)
        pf.first_line_indent = Pt(-21)
        pf.space_after = Pt(3)
        pf.line_spacing = 1.25
        run = p.add_run(ref)
        set_run_font(run, size=9.5)


def section_appendix() -> None:
    doc.add_page_break()
    heading("附录 A　关键代码", 1)
    body(
        "下列代码摘自本工程的 src/cifar_resnet.py 与 src/train_repro.py，分别对应模型定义、"
        "逐样本增强与 64k 迭代训练循环。完整代码、配置与训练日志随报告一并提交。",
    )
    picture(FIGS / "code1_model.png", 13.2,
            "图 A1　basic block 与 option A 零填充恒等捷径")
    picture(FIGS / "code2_aug.png", 13.2,
            "图 A2　逐样本增强：每张图独立采样裁剪偏移与翻转")
    picture(FIGS / "code3_train.png", 13.2,
            "图 A3　64k 迭代训练循环与学习率阶梯")


def main() -> None:
    setup_document()
    cover()
    abstract()

    section_intro()
    section_related()

    # 3 方法：在 3.1 末尾插入数据图（图 7、图 8）
    section_method()

    section_env()
    section_results()
    section_discussion()
    section_conclusion()
    section_references()
    section_appendix()

    OUT_DOCX.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT_DOCX)

    # word count (Chinese characters in paragraphs + tables)
    text = "\n".join(p.text for p in doc.paragraphs)
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    print(f"saved {OUT_DOCX}")
    print(f"paragraphs={len(doc.paragraphs)} cjk_chars={cjk} tables={len(doc.tables)} "
          f"images={len(doc.inline_shapes)}")


if __name__ == "__main__":
    main()
