"""Build the Chinese midterm report as a styled DOCX (converted to PDF afterwards)."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "outputs" / "figures"
ASSETS = ROOT / "report" / "assets"
RUNS = ROOT / "outputs" / "runs"
OUT_DOCX = ROOT / "report" / "深度学习期中作业_报告.docx"

NAVY = RGBColor(0x1F, 0x3A, 0x5F)
BLUE = RGBColor(0x2F, 0x6D, 0xB3)
GRAY = RGBColor(0x59, 0x59, 0x59)
LIGHT_GRAY = RGBColor(0x7F, 0x7F, 0x7F)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
GOLD = RGBColor(0xBF, 0x90, 0x00)
RED = RGBColor(0x9C, 0x1B, 0x1B)

BODY_FONT = "宋体"
HEAD_FONT = "黑体"
LATIN_FONT = "Times New Roman"


# --------------------------------------------------------------------------- #
# Low-level DOCX helpers
# --------------------------------------------------------------------------- #
def set_run_font(run, size=12, bold=False, color=None, latin=LATIN_FONT, east=BODY_FONT,
                 italic=False):
    run.font.name = latin
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), east)
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    if color is not None:
        run.font.color.rgb = color


def add_rich(paragraph, text, size=12, bold=False, color=None, east=BODY_FONT):
    """Add text supporting **bold** segments."""
    for i, part in enumerate(text.split("**")):
        if not part:
            continue
        run = paragraph.add_run(part)
        set_run_font(run, size=size, bold=bold or (i % 2 == 1), color=color, east=east)


def body(text, indent=True, size=12, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_before=0,
         space_after=0, line_spacing=1.45, bold=False, color=None, keep=False):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.alignment = align
    if indent:
        pf.first_line_indent = Pt(size * 2)
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.line_spacing = line_spacing
    pf.keep_with_next = keep
    add_rich(p, text, size=size, bold=bold, color=color)
    return p


def heading(text, level=1):
    p = doc.add_paragraph(style=f"Heading {level}")
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    if level == 1:
        set_run_font(run, size=16, bold=True, color=NAVY, east=HEAD_FONT)
        p.paragraph_format.space_before = Pt(16)
        p.paragraph_format.space_after = Pt(8)
    elif level == 2:
        set_run_font(run, size=13.5, bold=True, color=NAVY, east=HEAD_FONT)
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(4)
    else:
        set_run_font(run, size=12, bold=True, color=RGBColor(0x33, 0x33, 0x33), east=HEAD_FONT)
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(2)
    return p


def caption(text, before=4, after=10):
    p = doc.add_paragraph()
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.keep_with_next = False
    run = p.add_run(text)
    set_run_font(run, size=9.5, bold=False, color=GRAY, east=BODY_FONT)
    return p


def picture(path, width_cm, caption_text=None, cap_before=6, cap_after=10):
    if not Path(path).exists():
        raise FileNotFoundError(path)
    p = doc.add_paragraph()
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(cap_before)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.keep_with_next = True
    run = p.add_run()
    run.add_picture(str(path), width=Cm(width_cm))
    if caption_text:
        caption(caption_text, before=3, after=cap_after)


def formula(path, width_cm, number=None):
    p = doc.add_paragraph()
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(1)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(path), width=Cm(width_cm))
    if number:
        q = doc.add_paragraph()
        q.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        q.paragraph_format.space_before = Pt(0)
        q.paragraph_format.space_after = Pt(4)
        r = q.add_run(number)
        set_run_font(r, size=9, color=GRAY)


def shade(cell, hex_color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), hex_color)
    shd.set(qn("w:val"), "clear")
    tcPr.append(shd)


def set_cell_margins(cell, top=55, start=80, bottom=55, end=80):
    tcPr = cell._tc.get_or_add_tcPr()
    mar = OxmlElement("w:tcMar")
    for name, value in (("top", top), ("left", start), ("bottom", bottom), ("right", end)):
        node = OxmlElement(f"w:{name}")
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")
        mar.append(node)
    tcPr.append(mar)


def table_borders(table, color="B4C6E7"):
    tblPr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), color)
        borders.append(el)
    tblPr.append(borders)


def table_caption(text):
    p = doc.add_paragraph()
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    set_run_font(r, size=9.5, bold=True, color=GRAY, east=BODY_FONT)


def add_table(headers, rows, widths, font_size=9.0, left_cols=(0,), caption_text=None):
    if caption_text:
        table_caption(caption_text)
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table.width = Cm(sum(widths))
    table_borders(table)
    hdr = table.rows[0]
    trPr = hdr._tr.get_or_add_trPr()
    cant = OxmlElement("w:cantSplit")
    trPr.append(cant)
    tblHeader = OxmlElement("w:tblHeader")
    tblHeader.set(qn("w:val"), "true")
    trPr.append(tblHeader)
    for i, h in enumerate(headers):
        cell = hdr.cells[i]
        cell.width = Cm(widths[i])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        shade(cell, "1F3A5F")
        set_cell_margins(cell)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(str(h))
        set_run_font(r, size=font_size, bold=True, color=WHITE, east=HEAD_FONT)
    for ridx, row in enumerate(rows):
        tr = table.add_row()
        trPr = tr._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
        for i, val in enumerate(row):
            cell = tr.cells[i]
            cell.width = Cm(widths[i])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            if ridx % 2 == 1:
                shade(cell, "F2F6FB")
            set_cell_margins(cell)
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.1
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if i in left_cols else WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run(str(val))
            set_run_font(r, size=font_size, east=BODY_FONT)
    # Keep the whole table on one page; our tables are all shorter than a page.
    for row in table.rows[:-1]:
        for cell in row.cells:
            for p in cell.paragraphs:
                p.paragraph_format.keep_with_next = True
    # small spacer after table
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 0.8
    return table


def add_page_field(paragraph):
    run = paragraph.add_run()
    fld = OxmlElement("w:fldChar"); fld.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText"); instr.set(qn("xml:space"), "preserve"); instr.text = " PAGE "
    sep = OxmlElement("w:fldChar"); sep.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t"); text.text = "1"
    end = OxmlElement("w:fldChar"); end.set(qn("w:fldCharType"), "end")
    run._r.append(fld); run._r.append(instr); run._r.append(sep); run._r.append(text); run._r.append(end)
    set_run_font(run, size=9, color=LIGHT_GRAY, latin="Times New Roman")


def add_header_footer(section):
    section.header.is_linked_to_previous = False
    section.footer.is_linked_to_previous = False
    hp = section.header.paragraphs[0]
    hp.paragraph_format.tab_stops.add_tab_stop(Cm(16.0), WD_TAB_ALIGNMENT.RIGHT)
    r1 = hp.add_run("《深度学习》课程期中作业")
    set_run_font(r1, size=8.5, color=LIGHT_GRAY, east=BODY_FONT)
    r2 = hp.add_run("\t基于 ResNet-18 的 CIFAR-10 小样本图像分类")
    set_run_font(r2, size=8.5, color=LIGHT_GRAY, east=BODY_FONT)
    pPr = hp._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single"); bottom.set(qn("w:sz"), "4")
    bottom.set(qn("w:space"), "4"); bottom.set(qn("w:color"), "BFBFBF")
    pBdr.append(bottom); pPr.append(pBdr)

    fp = section.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = fp.add_run("— 第 ")
    set_run_font(r, size=9, color=LIGHT_GRAY)
    add_page_field(fp)
    r = fp.add_run(" 页 —")
    set_run_font(r, size=9, color=LIGHT_GRAY)


def set_section_page(section):
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.4)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)
    section.header_distance = Cm(1.25)
    section.footer_distance = Cm(1.2)


def page_number_start(section, start=1):
    sectPr = section._sectPr
    pg = sectPr.find(qn("w:pgNumType"))
    if pg is None:
        pg = OxmlElement("w:pgNumType")
        cols = sectPr.find(qn("w:cols"))
        if cols is not None:
            cols.addprevious(pg)
        else:
            sectPr.append(pg)
    pg.set(qn("w:start"), str(start))


# --------------------------------------------------------------------------- #
# Statistics
# --------------------------------------------------------------------------- #
def pct(x):
    return f"{x * 100:.2f}"


def load_stats():
    meta = json.loads((ROOT / "data" / "meta.json").read_text(encoding="utf-8"))
    data = {}
    for run in ["simplecnn_strong", "resnet18_basic", "resnet18_strong_nols", "resnet18_strong"]:
        metrics = json.loads((RUNS / run / "eval" / "metrics.json").read_text(encoding="utf-8"))
        summary = json.loads((RUNS / run / "summary.json").read_text(encoding="utf-8"))
        data[run] = {"m": metrics, "s": summary}
    main = data["resnet18_strong"]["m"]
    stats = {
        "meta": meta,
        "data": data,
        "main": main,
        "main_acc": main["test_acc"],
        "main_f1": main["f1_macro"],
        "main_top3": main["test_top3_acc"],
        "main_ece": main["ece_15bin"],
        "main_nll": main["nll"],
        "main_brier": main["brier"],
        "main_loss": data["resnet18_strong"]["s"]["test_loss"],
        "best_epoch": data["resnet18_strong"]["s"]["best_epoch"],
        "best_val": data["resnet18_strong"]["s"]["best_val_acc"],
        "train_time": data["resnet18_strong"]["s"]["total_train_time_s"],
        "basic_acc": data["resnet18_basic"]["m"]["test_acc"],
        "simple_acc": data["simplecnn_strong"]["m"]["test_acc"],
        "nols_acc": data["resnet18_strong_nols"]["m"]["test_acc"],
        "basic_f1": data["resnet18_basic"]["m"]["f1_macro"],
        "simple_f1": data["simplecnn_strong"]["m"]["f1_macro"],
        "nols_f1": data["resnet18_strong_nols"]["m"]["f1_macro"],
        "nols_ece": data["resnet18_strong_nols"]["m"]["ece_15bin"],
    }
    stats["d_basic"] = (stats["main_acc"] - stats["basic_acc"]) * 100
    stats["d_simple"] = (stats["main_acc"] - stats["simple_acc"]) * 100
    stats["d_nols"] = (stats["main_acc"] - stats["nols_acc"]) * 100
    stats["gap_val_test"] = (stats["best_val"] - stats["main_acc"]) * 100
    stats["silhouette"] = 0.530
    return stats


def fmt_signed(x):
    return f"{x:.2f}"


# --------------------------------------------------------------------------- #
# Document content
# --------------------------------------------------------------------------- #
doc = None


def cover(stats):
    global doc
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(26)
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("2026—2027 学年第一学期")
    set_run_font(r, size=11, color=LIGHT_GRAY, east=BODY_FONT)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("《深度学习》课程期中作业")
    set_run_font(r, size=15, bold=True, color=BLUE, east=HEAD_FONT)

    # decorative rule
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(22)
    p.paragraph_format.space_after = Pt(22)
    pPr = p._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single"); bottom.set(qn("w:sz"), "18")
    bottom.set(qn("w:space"), "1"); bottom.set(qn("w:color"), "1F3A5F")
    pBdr.append(bottom); pPr.append(pBdr)

    title_lines = ["基于残差卷积网络的", "小样本图像分类研究"]
    for line in title_lines:
        p = doc.add_paragraph()
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.25
        r = p.add_run(line)
        set_run_font(r, size=26, bold=True, color=NAVY, east=HEAD_FONT)

    p = doc.add_paragraph()
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(12)
    r = p.add_run("—— 以 CIFAR-10 子集为例")
    set_run_font(r, size=14, color=GRAY, east=BODY_FONT)

    p = doc.add_paragraph()
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(10)
    r = p.add_run("DATA · MODEL · LOSS · HYPERPARAMETERS")
    set_run_font(r, size=9, color=BLUE, east=LATIN_FONT, latin="Times New Roman")

    # information form
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(44)
    info = doc.add_table(rows=5, cols=2)
    info.alignment = WD_TABLE_ALIGNMENT.CENTER
    info.autofit = False
    for row in info.rows:
        row.height = Cm(1.05)
    labels = ["学生姓名", "学　　号", "专业班级", "指导教师", "提交日期"]
    values = ["", "", "", "", "2026 年 11 月 28 日"]
    for i, (lab, val) in enumerate(zip(labels, values)):
        c0, c1 = info.rows[i].cells
        c0.width = Cm(3.4); c1.width = Cm(8.2)
        c0.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        c1.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p0 = c0.paragraphs[0]; p0.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r = p0.add_run(lab + "：")
        set_run_font(r, size=12, color=GRAY, east=BODY_FONT)
        p1 = c1.paragraphs[0]; p1.alignment = WD_ALIGN_PARAGRAPH.LEFT
        r = p1.add_run(val)
        set_run_font(r, size=12, color=GRAY, east=BODY_FONT)
        # bottom rule for the value cell
        tcPr = c1._tc.get_or_add_tcPr()
        borders = OxmlElement("w:tcBorders")
        bottom = OxmlElement("w:bottom")
        bottom.set(qn("w:val"), "single"); bottom.set(qn("w:sz"), "4")
        bottom.set(qn("w:space"), "0"); bottom.set(qn("w:color"), "BFBFBF")
        borders.append(bottom); tcPr.append(borders)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(44)
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("提交邮箱：1285569362@qq.com")
    set_run_font(r, size=10.5, color=GRAY, east=BODY_FONT)
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("代码、训练日志与全部图表随报告一并提交")
    set_run_font(r, size=9, color=LIGHT_GRAY, east=BODY_FONT)


def abstract(stats):
    p = doc.add_paragraph()
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(10)
    r = p.add_run("摘　要")
    set_run_font(r, size=16, bold=True, color=NAVY, east=HEAD_FONT)

    text = (
        "小样本图像分类是深度学习走向数据受限场景时必须面对的问题。深层卷积网络参数规模大，"
        "在训练样本不足时容易过拟合，验证集与测试集表现也会出现明显波动。本文以 CIFAR-10 为基础，"
        "从官方 50,000 张训练图像中分层抽取 10,000 张作为训练集、2,000 张作为验证集，"
        "并保持官方 10,000 张测试集完全不动，构建了一个类别均衡、可复现的小样本实验协议。"
        "模型方面，本文将标准 ResNet-18 改造为适合 32×32 输入的 ResNet-18-CIFAR：使用 3×3 步长 1 的 stem，"
        "去掉 7×7 卷积与最大池化，保留四个残差阶段，并以全局平均池化和 Dropout 代替全连接堆叠。"
        "训练方面，采用随机裁剪、水平翻转、颜色抖动和随机擦除组成的强数据增强，"
        "使用带标签平滑的交叉熵损失、SGD-Nesterov 优化器、余弦退火学习率、梯度裁剪和 FP16 混合精度。"
    )
    body(text, indent=True, size=12, line_spacing=1.5)
    text2 = (
        f"在 NVIDIA GeForce RTX 5070 Laptop GPU 上完成全部训练与测试。本文模型在测试集上取得 "
        f"{pct(stats['main_acc'])}% 的 Top-1 准确率、{pct(stats['main_f1'])}% 的宏平均 F1 和 "
        f"{pct(stats['main_top3'])}% 的 Top-3 准确率；相比参数量仅 1.18 M 的 SimpleCNN 基线提高 "
        f"{fmt_signed(stats['d_simple'])} 个百分点，相比仅使用基础增强的 ResNet-18 提高 "
        f"{fmt_signed(stats['d_basic'])} 个百分点，相比去掉标签平滑的强增强模型提高 "
        f"{fmt_signed(stats['d_nols'])} 个百分点。混淆矩阵显示主要错误集中在猫/狗、鸟/飞机和汽车/卡车等"
        "视觉相似类别；t-SNE 特征可视化得到 0.530 的轮廓系数，说明模型学到的深层表示具有较好的类间可分性；"
        "Grad-CAM 表明正确样本的高响应区域通常落在目标主体上，而高置信度错误样本更容易受到背景和局部纹理影响。"
        "本文进一步报告了参数量、模型大小、单张推理延迟和批量吞吐，并给出完整的超参数、训练曲线、类别级指标与关键代码，"
        "为小样本图像分类实验提供了一份可复现的参考。"
    )
    body(text2, indent=True, size=12, line_spacing=1.5)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.line_spacing = 1.4
    r = p.add_run("关键词：")
    set_run_font(r, size=12, bold=True, east=HEAD_FONT)
    r = p.add_run("小样本图像分类；残差网络；数据增强；标签平滑；Grad-CAM")
    set_run_font(r, size=12, east=BODY_FONT)
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(2)
    r = p.add_run("中图分类号：TP391.41　　　文献标识码：A")
    set_run_font(r, size=10, color=GRAY, east=BODY_FONT)
    doc.add_page_break()


def section_intro(stats):
    heading("1　引言", 1)
    body(
        "图像分类是计算机视觉中最基础、也是最能体现表示学习能力的任务之一。过去十余年，"
        "卷积神经网络（Convolutional Neural Network, CNN）凭借局部连接、权值共享和层次化特征提取，"
        "在通用物体识别上取得了显著进展。以 ResNet 为代表的残差网络通过捷径连接缓解了深层网络的退化问题，"
        "使上百层的网络可以稳定训练，并成为后续大量视觉模型的基础骨干[2,12]。"
    )
    body(
        "然而，这类模型的成功在很大程度上依赖大规模、高质量的标注数据。当训练样本从数万、数十万下降到数千时，"
        "模型容量与样本量之间的不匹配会迅速暴露：训练损失可以降到很低，验证损失却在若干轮后反弹；"
        " batch normalization 的统计量在小批量上不稳定；模型对背景、纹理和拍摄条件产生 shortcut 依赖；"
        "不同随机种子之间的结果差异也会明显增大。因此，小样本条件下的网络设计、正则化和训练策略，"
        "仍然是深度学习实际落地时需要认真研究的问题。"
    )
    body(
        "CIFAR-10 是研究该问题的合适载体。它包含 10 个常见类别、60,000 张 32×32 彩色图像，"
        "类别语义清晰但分辨率低、背景复杂，既有足够难度，又能在单张消费级显卡上完成多组对照实验[1]。"
        "本文并不追求在完整 CIFAR-10 上刷新精度，而是刻意构建一个受控的小样本协议：只使用官方训练集的 20%"
        "（每类 1,000 张，共 10,000 张）进行训练，另取每类 200 张作为验证集，官方测试集全部保留用于最终评估。"
        "这样既能观察深层网络在数据受限时的真实表现，也便于在有限算力下完成多组消融实验。"
    )
    body(
        "围绕这一协议，本文完成的主要工作包括：（1）给出数据划分、预处理、增强、模型、损失、优化器和评价指标的"
        "完整定义，固定随机种子与数据索引，保证实验可复现；（2）将 ResNet-18 改造为适配 32×32 输入的 "
        "ResNet-18-CIFAR，并系统比较 SimpleCNN、基础增强 ResNet-18、强增强 ResNet-18 以及去掉标签平滑的变体；"
        "（3）除总体准确率外，同时报告宏平均精确率、召回率、F1、Top-3 准确率、混淆矩阵、ECE、NLL、Brier 分数、"
        "参数量与推理延迟，避免只用单一指标评价模型；（4）使用 t-SNE 和 Grad-CAM 对表示空间与决策依据进行可视化，"
        "并结合高置信度错误样本分析模型的失败模式。"
    )
    body(
        "全文共六节。第 1 节介绍研究背景与目标；第 2 节回顾卷积网络、残差学习和面向小样本的正则化方法；"
        "第 3 节给出 DATA、MODEL、LOSS 与超参数的具体设计；第 4 节说明实验设备、软件框架和复现流程；"
        "第 5 节展示并分析实验结果；第 6 节总结结论、局限与后续工作。"
    )

    heading("2　相关理论", 1)
    heading("2.1　卷积神经网络与残差学习", 2)
    body(
        "卷积层是 CNN 的核心。对于输入特征图 X 和卷积核 W，卷积操作在局部感受野上计算加权和，"
        "并通过权值共享显著减少参数量；多个卷积层堆叠后，网络由边缘、颜色等低层特征逐步组合成部件和语义区域。"
        "在实际网络中，卷积之后通常接 Batch Normalization（BN），对每个通道的激活做标准化，"
        "以缓解内部协变量偏移、允许更大的学习率并加快收敛[3]；随后使用 ReLU 等非线性激活增强表示能力。"
        "池化或步长卷积负责降低空间分辨率，全局平均池化（GAP）则把每个通道压缩为一个标量，"
        "在分类任务中替代大规模全连接层，减少参数量并降低过拟合风险。"
    )
    body(
        "随着网络加深，梯度消失和退化问题会让训练误差不降反升。ResNet 的核心思想不是直接学习目标映射 H(x)，"
        "而是学习残差 F(x)=H(x)−x，再通过捷径连接把输入加回输出："
    )
    formula(ASSETS / "formula_residual.png", 8.0, "（2-1）")
    body(
        "当恒等映射最优时，网络只需把残差逼近为零，优化难度显著降低；捷径连接也为梯度提供了一条直接回传的路径，"
        "使深层网络可以稳定训练[2]。ResNet-18 由四个阶段组成，每个阶段堆叠两个 BasicBlock。"
        "每个 BasicBlock 包含两个 3×3 卷积、两个 BN 和一个 ReLU，捷径在输入输出维度不一致时使用 1×1 卷积和 BN 做投影，"
        "否则直接做恒等映射。本文采用的 3×3 卷积均使用 padding=1，因此同阶段内的特征图尺寸保持不变。"
    )
    body(
        "标准 ResNet 面向 224×224 的 ImageNet 输入，第一层使用 7×7、步长 2 的卷积，再接 3×3 最大池化，"
        "特征图会被快速下采样到 56×56。若直接套用到 32×32 的 CIFAR-10，stage 1 之前就只剩 8×8，"
        "会丢失过多空间细节。本文因此去掉 7×7 卷积和最大池化，改用 3×3、步长 1 的 stem，"
        "让 stage 1 保持 32×32，再由 stage 2、3、4 分别下采样到 16×16、8×8 和 4×4。"
        "这一改动在 CIFAR 系列小图像分类中是常见做法，参数量与原版 ResNet-18 基本一致。"
    )

    heading("2.2　小样本条件下的正则化", 2)
    body(
        "小样本训练的核心矛盾是模型容量远大于有效样本量。缓解过拟合的常见手段包括数据增强、权重衰减、Dropout、"
        "标签平滑、早停以及各种数据混合策略。数据增强通过对图像做保持语义的随机变换，"
        "人为扩大训练分布，使模型不依赖于固定的位置、颜色或局部纹理；随机裁剪、水平翻转、颜色抖动和随机擦除"
        "是图像分类中最常用的组合之一[8]。Dropout 在训练时随机屏蔽一部分神经元，"
        "相当于对大量子网络做隐式集成，从而降低特征之间的共适应[4]。权重衰减则通过对参数范数施加惩罚，"
        "限制模型的有效容量。"
    )
    body(
        "标签平滑（label smoothing）是另一种简单而有效的正则化方法。它把 one-hot 标签中的 1 替换为 1−ε+ε/C，"
        "把其余类别的 0 替换为 ε/C，其中 C 为类别数、ε 为平滑系数[7]。这样模型不会被迫把正确类的 logit 推向无穷大，"
        "从而减轻过度自信，改善置信度校准，并在一定程度上提升泛化能力。本文在训练损失中使用 ε=0.1 的标签平滑，"
        "在验证和测试时仍使用标准交叉熵，以便与其他模型进行可比的损失比较。"
    )
    body(
        "此外，余弦退火学习率、warmup、梯度裁剪和混合精度训练虽然不直接改变模型结构，却会显著影响小样本训练的稳定性。"
        "余弦退火让学习率在训练后期平滑地趋近于零，使模型有机会收敛到更平坦的极小值[6]；"
        "warmup 则在训练初期使用较小学习率，避免随机初始化阶段的大梯度破坏 BN 统计量。"
        "本文把这些策略与强增强、标签平滑组合起来，构成完整的训练方案。"
    )


def section_method(stats):
    heading("3　方法", 1)
    heading("3.1　数据（DATA）", 2)
    body(
        "实验数据来自 CIFAR-10[1]。该数据集共 60,000 张 32×32 的 RGB 图像，包含飞机、汽车、鸟、猫、鹿、狗、青蛙、马、"
        "船和卡车 10 个类别，官方划分为 50,000 张训练图像和 10,000 张测试图像。原始训练集每类 5,000 张，"
        "类别完全均衡；图像分辨率低、类内姿态和背景差异大，类间又存在明显相似性，适合观察小样本条件下的泛化能力。"
    )
    body(
        "本文从官方训练集中按类别分层抽取样本：每类随机取 1,000 张组成训练集，再取 200 张组成验证集，"
        "剩余图像不参与训练和选模；官方测试集 10,000 张（每类 1,000 张）只在最终评估时使用一次。"
        "划分前固定随机种子 2026，并保存训练/验证/测试索引，确保所有对比模型使用完全相同的数据顺序与样本集合。"
        "这样既避免了测试集泄漏，也避免了不同模型因数据划分不同而造成的不可比。具体规模见表 1。"
    )
    add_table(
        ["子集", "每类样本数", "总样本数", "用途"],
        [["训练集", "1,000", "10,000", "参数学习与数据增强"],
         ["验证集", "200", "2,000", "选择最佳 checkpoint、观察过拟合"],
         ["测试集", "1,000", "10,000", "最终指标测试，不参与训练与选模"]],
        [3.2, 3.4, 3.4, 6.0],
        font_size=9.5,
        left_cols=(0, 3),
        caption_text="表 1　CIFAR-10 小样本实验的数据划分",
    )
    body(
        "在训练集上统计得到的 RGB 均值为 [0.4903, 0.4817, 0.4458]，标准差为 [0.2450, 0.2414, 0.2599]，"
        "所有图像在输入网络前都按该均值和标准差做逐通道标准化。图 1 给出每类随机抽取的 5 张训练图像，"
        "可以看到同一类别内部存在较大的姿态、光照和背景差异，部分目标只占图像很小区域；"
        "图 2 则验证了三个子集在类别上的完全均衡。"
    )
    picture(FIG / "fig01_samples.png", 15.8, "图 1　CIFAR-10 小样本训练集图像样例（每类随机抽取 5 张）")
    picture(FIG / "fig02_distribution.png", 15.6, "图 2　训练集、验证集与测试集的类别分布")

    body(
        "训练阶段使用强数据增强：先对图像四周做 4 像素的反射填充，再随机裁剪回 32×32；以 0.5 的概率水平翻转；"
        "对亮度、对比度和饱和度分别施加 0.2 幅度的颜色抖动；最后以 0.2 的概率随机擦除一个面积占比 2%—15% 的矩形区域，"
        "擦除区域以归一化后的零值填充（对应数据集的平均颜色）。验证集和测试集只做标准化，不做任何随机变换。"
        "图 3 展示了同一张青蛙图像经过 7 次随机增强后的结果。增强后的图像仍然保留类别语义，但位置、颜色和局部可见性"
        "发生了明显变化，这迫使网络学习更鲁棒的特征。"
    )
    picture(FIG / "fig03_augmentation.png", 15.8, "图 3　强数据增强策略示意（随机裁剪、翻转、颜色抖动与随机擦除）")
    body(
        "为了减少 32×32 小图在 CPU 上逐张做 PIL 变换的开销，本文将 10,000 张训练图像以 uint8 形式常驻显存，"
        "使用 torchvision v2 的批量变换在 GPU 上完成增强。该实现不改变增强的统计含义，但把单个 epoch 的数据准备时间"
        "从数十秒降低到毫秒级，使多组 160 epoch 的对照实验可以在可接受的时间内完成。"
    )

    heading("3.2　模型（MODEL）", 2)
    body(
        "本文主模型为 ResNet-18-CIFAR，结构如图 4 所示。输入 32×32×3 的图像先经过 3×3、64 通道、步长 1 的 stem，"
        "随后依次通过四个残差阶段：stage 1 保持 32×32、64 通道；stage 2 在第一个 BasicBlock 中使用步长 2，"
        "输出 16×16、128 通道；stage 3 输出 8×8、256 通道；stage 4 输出 4×4、512 通道。每个阶段由两个 BasicBlock 组成，"
        "每个 BasicBlock 包含两个 3×3 卷积和相应的 BN、ReLU，捷径在维度变化时使用 1×1 卷积做投影。"
        "最后使用 4×4 全局平均池化得到 512 维特征，经过 Dropout（p=0.2）和 10 类线性分类器输出 logits。"
    )
    picture(FIG / "fig05_architecture.png", 15.8, "图 4　ResNet-18-CIFAR 的网络结构与 BasicBlock 残差连接")
    body(
        f"该模型共有 {stats['main']['params']:,} 个可训练参数，按 FP32 存储约 "
        f"{stats['main']['model_size_mb']:.2f} MB。作为对照，本文还实现了一个 VGG 风格的 SimpleCNN："
        "四个卷积阶段分别使用 32、64、128、256 个通道，每个阶段由两个 3×3 卷积、BN、ReLU 和 2×2 最大池化组成，"
        "最后接全局平均池化、Dropout（p=0.3）和线性分类器，参数量约 1.18 M。"
        "SimpleCNN 不含残差连接，用来观察“残差结构”本身在小样本协议下是否带来收益；两个模型使用完全相同的"
        "数据划分、增强、损失、优化器和训练轮数，以保证比较公平。本文模型的参数量约为训练样本数的 1,117 倍，"
        "属于典型的高容量模型/小样本设置，这也是后文需要重点观察过拟合与正则化效果的原因。"
    )

    heading("3.3　损失函数（LOSS）", 2)
    body(
        "训练损失采用带标签平滑的多分类交叉熵。设第 i 个样本的的真实类别为 y_i，模型输出的类别概率为 p_{i,c}，"
        "类别数为 C=10，平滑系数为 ε=0.1，则平滑后的目标分布和损失分别为："
    )
    formula(ASSETS / "formula_loss.png", 12.2, "（3-1）")
    body(
        "其中 y_{i,c} 为 one-hot 标签，p_{i,c} 由 logits 经 softmax 得到。标签平滑把正确类的目标从 1 降为 "
        "1−ε+ε/C=0.91，把其余类从 0 升为 ε/C=0.01，使模型不会为了压低其余类的概率而把正确类 logit 推到极端值。"
        "直观上，这相当于在标签空间加入一个均匀分布的“噪声下限”，可以减轻过拟合和过度自信。"
        "需要强调的是，标签平滑后的损失存在理论下界：当模型输出恰好等于平滑标签分布时，损失约为 0.500。"
        "因此本文训练损失在 0.50 附近趋于平台，并不意味着模型没有学好，而是损失定义本身决定了它不能降到 0。"
    )
    body(
        "验证集和测试集统一使用标准交叉熵（不进行标签平滑），这样不同模型的验证损失可以在同一尺度上比较，"
        "也便于观察模型是否过拟合。训练时只根据验证集 Top-1 准确率保存最佳 checkpoint，测试集不参与任何模型选择。"
    )

    heading("3.4　优化策略与超参数", 2)
    body(
        "优化器选用 SGD，动量为 0.9，并使用 Nesterov 加速；初始学习率为 0.1，权重衰减为 5×10⁻⁴，"
        "batch size 为 128。虽然 Adam 等自适应方法在训练初期收敛更快[5]，但在小样本卷积网络上，"
        "SGD + Nesterov 往往具有更稳定的泛化表现，因此本文选择 SGD。学习率采用带 warmup 的余弦退火：前 5 个 epoch 从 0.02 线性上升到 0.1，"
        "之后按余弦曲线下降到 0，公式为："
    )
    formula(ASSETS / "formula_cosine.png", 9.6, "（3-2）")
    body(
        "其中 η_max=0.1、η_min=0、T 为退火总轮数。训练共 160 个 epoch，使用 FP16 混合精度和动态损失缩放，"
        "并在反向传播后对梯度范数做 1.0 的裁剪，以抑制小批量训练中的偶发大梯度。"
        "所有模型使用相同的训练预算；随机种子固定为 2026，但由于 cuDNN 会自动选择卷积算法，"
        "不同运行之间仍可能存在极小的数值差异。完整的超参数见表 2。"
    )
    add_table(
        ["项目", "设置", "项目", "设置"],
        [["输入尺寸", "32×32×3", "训练轮数", "160"],
         ["batch size", "128", "优化器", "SGD + Nesterov"],
         ["初始学习率", "0.1", "动量", "0.9"],
         ["学习率调度", "余弦退火 + 5 epoch warmup", "权重衰减", "5×10⁻⁴"],
         ["标签平滑 ε", "0.1", "Dropout", "0.2（ResNet）/ 0.3（SimpleCNN）"],
         ["梯度裁剪", "1.0", "混合精度", "FP16 + GradScaler"],
         ["随机种子", "2026", "数据增强", "随机裁剪、翻转、颜色抖动、随机擦除"]],
        [2.8, 5.0, 2.7, 5.5],
        font_size=8.8,
        left_cols=(0, 2),
        caption_text="表 2　训练超参数设置",
    )

    heading("3.5　评价指标", 2)
    body(
        "本文以 Top-1 准确率作为主要指标，同时报告 Top-3 准确率。对于第 c 类，精确率 P_c、召回率 R_c 和 F1 分数定义为 "
        "P_c=TP_c/(TP_c+FP_c)、R_c=TP_c/(TP_c+FN_c)、F1_c=2P_cR_c/(P_c+R_c)；宏平均 F1 为 10 个类别 F1 的算术平均。"
        "由于测试集每类样本数相同，宏平均与加权平均的结果非常接近，本文以宏平均为主。"
        "混淆矩阵按真实类别归一化，用于观察具体类别的混淆方向。",
        align=WD_ALIGN_PARAGRAPH.LEFT,
    )
    body(
        "除准确率外，本文还使用负对数似然（NLL）、Brier 分数和期望校准误差（ECE）评价概率输出的质量。"
        "ECE 将预测置信度划分为 15 个等宽区间，计算每个区间内经验准确率与平均置信度之差的加权平均；"
        "ECE 越小，说明模型“说自己有多确定”与“实际有多正确”越一致。推理效率方面，"
        "在 batch size 为 1 和 128 时分别测量单批延迟与吞吐量，统计 200 次和 50 次前向的平均值。"
    )


def section_environment(stats):
    heading("4　实验设备与框架", 1)
    heading("4.1　硬件与软件环境", 2)
    body(
        "全部实验在一台 Windows 11 笔记本上完成，硬件与软件版本如表 3 所示。GPU 为 NVIDIA GeForce RTX 5070 Laptop，"
        "显存 8 GB；CPU 为 Intel Core i9-14900HX，32 个逻辑核心；系统内存 32 GB。"
        "训练框架为 PyTorch 2.11.0（CUDA 12.8 版本）[10] 与 torchvision 0.26.0，CUDA 运行时为 12.8，cuDNN 版本为 9.19.0。"
        "数据读取使用 PyArrow 与 Pillow，指标计算与 t-SNE 使用 scikit-learn，绘图使用 Matplotlib，"
        "报告由 python-docx 生成并转换为 PDF。"
    )
    add_table(
        ["项目", "配置"],
        [["CPU", "Intel Core i9-14900HX，32 个逻辑核心"],
         ["GPU", "NVIDIA GeForce RTX 5070 Laptop GPU，8 GB 显存，驱动 572.94"],
         ["内存 / 系统", "32 GB / Windows 11（10.0.26200）"],
         ["Python", "3.10.8"],
         ["深度学习框架", "PyTorch 2.11.0+cu128，torchvision 0.26.0+cu128"],
         ["CUDA / cuDNN", "CUDA 12.8 / cuDNN 9.19.0"],
         ["其他库", "NumPy 2.2.6，Matplotlib 3.10.9，scikit-learn 1.7.2，PyArrow 25.0.1"],
         ["训练精度", "FP16 混合精度（torch.amp）"]],
        [3.4, 12.4],
        font_size=9.2,
        left_cols=(0, 1),
        caption_text="表 3　实验设备与软件环境",
    )
    body(
        "在上述环境下，本文模型训练 160 个 epoch 的总耗时约 "
        f"{stats['train_time'] / 60:.1f} 分钟，平均每个 epoch 约 {stats['train_time'] / 160:.1f} 秒；"
        "四个模型的全部训练在约 30 分钟内完成。GPU 批量增强把数据准备从主要的 CPU 瓶颈变成了几乎可以忽略的开销，"
        "而 FP16 混合精度在不影响收敛的情况下进一步提升了吞吐。"
    )

    heading("4.2　实验流程与可复现性", 2)
    body(
        "实验流程分为五步：第一步，从 CIFAR-10 原始数据中按固定种子做分层划分，保存索引；"
        "第二步，在训练集上分别训练 SimpleCNN、ResNet-18 基础增强、ResNet-18 强增强和 ResNet-18 强增强无标签平滑"
        "四个配置，每个配置训练 160 epoch；第三步，每个 epoch 记录训练损失、验证损失、验证准确率和学习率，"
        "并按验证集 Top-1 准确率保存最佳 checkpoint；第四步，用最佳 checkpoint 在测试集上只评估一次，"
        "同时保存预测概率、特征和混淆矩阵；第五步，基于保存的输出生成图表并撰写报告。"
    )
    body(
        "为保证可复现，数据划分索引、每个模型的 config.json、history.csv、best.pt 与评估结果都保存在 outputs 目录；"
        "训练脚本、模型定义、评估脚本和绘图脚本一并提交。所有对比模型共享同一份数据索引和同一套评估代码，"
        "避免因实现细节不同造成偏差。需要说明的是，本文每组配置只训练了一次，"
        "报告中的差值应理解为该次运行下的观察结果，而非经过多次重复实验和显著性检验后的结论。"
    )


def section_results(stats):
    heading("5　实验结果与分析", 1)
    heading("5.1　训练过程与损失曲线", 2)
    body(
        "图 5 给出四个配置的训练损失、验证损失和验证准确率曲线。为了减少逐 epoch 波动对读图的影响，"
        "图中浅色细线为原始曲线，深色粗线为 5 点滑动平均。整体上，所有模型都能在前 20 个 epoch 内快速降低损失，"
        "随后进入缓慢提升阶段；强增强模型的初期收敛略慢，但在中后期表现出更好的验证集性能。"
    )
    picture(FIG / "fig06_training_curves.png", 15.8, "图 5　四种训练配置的损失曲线与验证集准确率")
    body(
        f"本文模型（ResNet-18 + 强增强 + 标签平滑）的训练损失从初始的约 2.08 下降到 0.50 左右，"
        f"验证损失从约 1.73 下降到 0.384，验证准确率从 37.2% 提升到最高 {pct(stats['best_val'])}%，"
        f"最佳 checkpoint 出现在第 {stats['best_epoch']} 个 epoch。训练损失在 0.50 附近形成平台，"
        "与 3.3 节分析的理论下界一致；此时训练准确率已达到 99.9%，说明模型对训练集的拟合已经非常充分。"
        "验证损失在最后阶段仍缓慢下降，但验证准确率的提升已经趋缓，说明继续增加训练轮数的边际收益有限。"
    )
    body(
        f"从图 5 还可以观察到两个现象。其一，基础增强的 ResNet-18 在约 100 epoch 后验证准确率增长明显放缓，"
        f"最终最佳验证准确率为 {pct(stats['data']['resnet18_basic']['s']['best_val_acc'])}%；"
        f"强增强 + 标签平滑把最佳验证准确率提升到 {pct(stats['best_val'])}%，说明正则化确实改善了泛化。"
        "其二，训练准确率与验证准确率之间存在约 8—9 个百分点的差距，表明即使使用了强增强、Dropout、权重衰减和标签平滑，"
        "11.17 M 参数的 ResNet-18 在 10,000 张训练样本上仍然存在一定过拟合。这是小样本任务的典型特征，"
        "也是后续可以继续改进的方向。"
    )

    heading("5.2　总体分类性能", 2)
    body(
        f"表 4 汇总了本文模型在官方测试集上的主要指标。模型取得 {pct(stats['main_acc'])}% 的 Top-1 准确率，"
        f"错误率为 {pct(1 - stats['main_acc'])}%；Top-3 准确率为 {pct(stats['main_top3'])}%，"
        f"说明绝大多数样本的真实类别都落在模型的前三个候选之中。宏平均精确率、召回率和 F1 分别为 "
        f"{pct(stats['main']['precision_macro'])}%、{pct(stats['main']['recall_macro'])}% 和 {pct(stats['main_f1'])}%，"
        "三者非常接近，符合测试集类别完全均衡的特点。"
    )
    add_table(
        ["指标", "数值", "指标", "数值"],
        [["测试集 Top-1 准确率", f"{pct(stats['main_acc'])}%", "测试集 Top-3 准确率", f"{pct(stats['main_top3'])}%"],
         ["宏平均精确率", f"{pct(stats['main']['precision_macro'])}%", "宏平均召回率", f"{pct(stats['main']['recall_macro'])}%"],
         ["宏平均 F1", f"{pct(stats['main_f1'])}%", "加权 F1", f"{pct(stats['main']['f1_weighted'])}%"],
         ["测试损失（标准 CE）", f"{stats['main_loss']:.4f}", "测试错误率", f"{pct(1 - stats['main_acc'])}%"],
         ["Brier 分数", f"{stats['main_brier']:.4f}", "ECE（15 箱）", f"{stats['main_ece']:.4f}"],
         ["参数量", f"{stats['main']['params']:,}", "FP32 模型大小", f"{stats['main']['model_size_mb']:.2f} MB"],
         ["Batch=1 延迟", f"{stats['main']['latency'][0]['ms_per_image']:.2f} ms/张",
          "Batch=128 吞吐", f"{stats['main']['latency'][1]['images_per_s']:,.0f} 张/秒"]],
        [4.2, 3.8, 4.2, 3.8],
        font_size=8.5,
        left_cols=(0, 2),
        caption_text="表 4　本文模型在 CIFAR-10 测试集上的主要指标",
    )
    body(
        f"与验证集最佳准确率 {pct(stats['best_val'])}% 相比，测试准确率下降了 {stats['gap_val_test']:.2f} 个百分点。"
        "这一差距并不意外：验证集只有 2,000 张，按二项分布估计，单次准确率的标准误约为 0.6 个百分点，"
        "最佳 checkpoint 又是在验证集上反复挑选得到的，因此验证集本身存在一定乐观偏差。"
        "测试集有 10,000 张，估计的标准误约为 0.3 个百分点，结果更稳定。本文在报告中同时给出验证集和测试集结果，"
        "并把测试集作为最终结论的依据。"
    )
    picture(FIG / "fig13_model_comparison.png", 14.8, "图 6　不同模型与训练策略的测试集准确率和宏平均 F1 对比")
    body(
        f"图 6 和表 6 给出四个配置的横向对比。ResNet-18 强增强 + 标签平滑的测试准确率为 {pct(stats['main_acc'])}%，"
        f"比 SimpleCNN 的 {pct(stats['simple_acc'])}% 高 {fmt_signed(stats['d_simple'])} 个百分点，"
        f"比基础增强 ResNet-18 的 {pct(stats['basic_acc'])}% 高 {fmt_signed(stats['d_basic'])} 个百分点，"
        f"比去掉标签平滑的强增强模型的 {pct(stats['nols_acc'])}% 高 {fmt_signed(stats['d_nols'])} 个百分点。"
        "在参数量约为 SimpleCNN 9.5 倍的情况下，ResNet-18 的收益并不是简单的“参数更多”，"
        "而是残差结构、强增强和标签平滑共同作用的结果；这一点在 5.8 节的消融分析中还会展开。"
    )

    heading("5.3　混淆矩阵与类别级分析", 2)
    body(
        "图 7 是按真实类别归一化的混淆矩阵，对角线数值即各类召回率。汽车、船、卡车和马的表现较好，"
        "召回率均在 92% 以上；青蛙为 91.7%，也处于较高水平。猫的召回率最低，仅为 76.8%，鸟和狗分别为 85.3% 和 83.7%。"
        "图 8 进一步给出各类的精确率、召回率和 F1。猫的 F1 只有 78.41%，是唯一低于 80% 的类别；"
        "汽车的 F1 最高，为 95.23%。"
    )
    picture(FIG / "fig07_confusion_matrix.png", 12.6, "图 7　本文模型在测试集上的归一化混淆矩阵（%）")
    picture(FIG / "fig08_per_class_metrics.png", 15.2, "图 8　各类别的精确率、召回率与 F1 分数")
    body(
        "错误主要集中在语义或外观相近的类别对：猫→狗 87 张、狗→猫 88 张，鸟→飞机 40 张、飞机→鸟 32 张，"
        "汽车→卡车 30 张、卡车→汽车 32 张，猫→鸟 41 张，飞机→船 27 张。猫和狗都属于毛茸茸的四足动物，"
        "在 32×32 分辨率下，耳朵、尾巴和面部细节经常模糊；鸟和飞机共享细长的轮廓与天空背景；"
        "汽车和卡车在正面或远景视角下只差车厢高度和比例。这些混淆说明模型已经学到了一定的形状和上下文先验，"
        "但在细粒度判别上仍然依赖低分辨率下并不可靠的局部线索。"
    )
    add_table(
        ["类别", "精确率 / %", "召回率 / %", "F1 / %", "支持数"],
        [[r["class"], f"{pct(r['precision'])}", f"{pct(r['recall'])}", f"{pct(r['f1'])}", str(r["support"])]
         for r in stats["main"]["per_class"]],
        [3.2, 3.2, 3.2, 3.2, 2.6],
        font_size=8.8,
        left_cols=(0,),
        caption_text="表 5　本文模型在测试集上的类别级指标",
    )

    heading("5.4　特征空间可视化", 2)
    body(
        "为了观察分类头之前的表示质量，本文从测试集中每类随机抽取 200 张，共 2,000 张图像，"
        "提取 ResNet-18 全局平均池化后的 512 维特征，先做 PCA 降至 50 维，再用 t-SNE 降到二维。"
        "结果如图 9 所示。相同颜色的点代表同一类别，理想情况下同类应聚成一簇、异类应彼此分离。"
    )
    picture(FIG / "fig09_tsne.png", 13.4, "图 9　测试集深层特征的 t-SNE 可视化（每类 200 张）")
    body(
        f"从图 9 可以看到，汽车、船、卡车、马和飞机形成了较为清晰的簇，彼此之间有明显的间隔；"
        f"青蛙、鸟、鹿和狗各自形成主簇，但边缘存在少量交叉；猫的簇与狗、鹿的簇有部分重叠，"
        f"这与混淆矩阵中猫/狗互混的现象一致。二维 t-SNE 空间上的轮廓系数为 {stats['silhouette']:.3f}，"
        "说明特征具有中等的类间可分性：模型已经学到了有效的语义表示，但受限于训练样本数量和 32×32 分辨率，"
        "仍有部分类别在特征空间中纠缠。需要强调的是，t-SNE 的邻域结构会受 perplexity 和随机初始化影响，"
        "这里的轮廓系数只作为定性观察的辅助，不应当作严格的聚类性能指标。"
    )

    heading("5.5　Grad-CAM 可解释性分析", 2)
    body(
        "为了判断模型是否“看对了地方”，本文对最后一个残差阶段的第二个卷积层使用 Grad-CAM[9]。"
        "具体做法是：前向传播得到目标类别的 logits，反向传播求该类别分数对特征图的梯度，"
        "对梯度做全局平均得到各通道权重，再对加权特征图做 ReLU 和双线性上采样，最后叠加到原图上。"
        "图 10 上排为四个正确分类样本，下排为四个高置信度错误样本，红色表示对当前预测类别贡献最大的区域。"
    )
    picture(FIG / "fig10_gradcam.png", 15.4, "图 10　正确样本与错误样本的 Grad-CAM 类激活图")
    body(
        "正确样本的激活区域大多集中在目标主体上：船的高响应落在船体，飞机落在机身和机翼，"
        "青蛙落在身体中央，汽车落在车头与车身。这说明模型并非完全依赖背景，而是在一定程度上学会了"
        "与类别语义一致的区域。错误样本的激活则更分散，有的落在与真实类别无关的纹理或背景上，"
        "有的只覆盖目标的局部边缘。例如“狗→飞机”的样本中，高响应集中在图像中央的亮色区域，"
        "而不是狗的身体；“卡车→飞机”的样本把注意力放在车头上方的天空和轮廓。"
        "这些现象与 5.6 节的高置信度错误分析相互印证：当目标较小、遮挡严重或背景具有强误导性时，"
        "模型容易抓住数据集中偶然相关的 shortcut。"
    )

    heading("5.6　错误样本分析", 2)
    body(
        "图 11 展示测试集中置信度最高的 12 个错误样本，并按“真实类别—预测类别”对去重，"
        "以免同一类混淆反复出现。可以看到，这些样本的预测置信度普遍在 0.91—0.94 之间，"
        "说明模型在犯错时仍然非常自信，这是小样本模型实际部署时最危险的一类失败。"
    )
    picture(FIG / "fig11_misclassified.png", 14.2, "图 11　测试集中置信度最高的 12 个错误样本")
    body(
        "这些错误大致可以归为四类。第一类是目标过小或被严重遮挡，例如青蛙只占画面的一小块，"
        "鸟被树枝分割成几个部分，模型只能根据颜色和背景做判断。第二类是类间外观高度相似，"
        "例如鹿与马、猫与狗、汽车与卡车，在低分辨率下轮廓和姿态几乎重合。第三类是标注本身存在歧义，"
        "CIFAR-10 的标签由人工标注，部分图像同时包含多个类别对象，模型预测了画面中更显眼的另一个对象。"
        "第四类是背景 shortcut，例如飞机常出现在天空、船常出现在水面，模型可能把天空或水面误当成类别证据。"
        "这些失败模式提示我们：仅靠总体准确率不足以说明模型可靠，需要结合混淆矩阵、置信度校准和可解释性分析"
        "综合判断。"
    )

    heading("5.7　置信度校准与推理效率", 2)
    body(
        "图 12(a) 是 15 箱可靠性图：横轴为预测置信度，纵轴为该置信度区间内的经验准确率，虚线为理想校准。"
        f"本文模型的 ECE 为 {stats['main_ece']:.3f}，即在整体上平均有约 {stats['main_ece'] * 100:.1f} 个百分点的"
        f"置信度—准确率偏差；去掉标签平滑后 ECE 上升到 {stats['nols_ece']:.3f}，说明标签平滑对校准有正向作用。"
        "图 12(b) 对比了正确与错误样本的置信度分布：正确样本的平均置信度为 "
        f"{stats['main']['mean_confidence_correct']:.3f}，错误样本仍有 {stats['main']['mean_confidence_wrong']:.3f}，"
        "两者在 0.9 附近都有明显的峰。这说明标签平滑虽然缓解了部分过度自信，但模型在分布外或困难样本上"
        "仍然会给出过高的概率。"
    )
    picture(FIG / "fig12_calibration.png", 15.4, "图 12　置信度校准与正确/错误样本的置信度分布")
    body(
        f"概率质量方面，测试集 NLL 为 {stats['main_nll']:.4f}，Brier 分数为 {stats['main_brier']:.4f}；"
        "作为参考，10 类均匀随机猜测的 NLL 为 ln10≈2.303，说明模型输出的概率分布已经显著优于随机。"
        "推理效率方面，batch size=1 时单张延迟约 "
        f"{stats['main']['latency'][0]['ms_per_image']:.2f} ms（约 {stats['main']['latency'][0]['images_per_s']:.0f} 张/秒），"
        f"batch size=128 时吞吐约 {stats['main']['latency'][1]['images_per_s']:,.0f} 张/秒。"
        "对于 32×32 的输入，这一速度完全可以满足实时或边缘端的小批量推理需求；模型 44.70 MB 的 FP32 大小也便于部署。"
    )

    heading("5.8　消融实验与讨论", 2)
    body(
        "表 6 把四个配置的参数量、最佳验证准确率、测试准确率、宏平均 F1 和训练时间放在一起对比。"
        "需要说明的是，四个配置共享同一数据划分和训练预算，但只运行了一次，因此表中的差值应结合随机波动理解。"
    )
    rows = []
    for run, name in [("simplecnn_strong", "SimpleCNN + 强增强"),
                      ("resnet18_basic", "ResNet-18 + 基础增强"),
                      ("resnet18_strong_nols", "ResNet-18 + 强增强（无标签平滑）"),
                      ("resnet18_strong", "ResNet-18 + 强增强 + 标签平滑（本文）")]:
        m = stats["data"][run]["m"]; s = stats["data"][run]["s"]
        rows.append([name, f"{m['params']:,}", f"{pct(s['best_val_acc'])}",
                     f"{pct(m['test_acc'])}", f"{pct(m['f1_macro'])}",
                     f"{s['total_train_time_s'] / 60:.1f}"])
    add_table(
        ["配置", "参数量", "最佳验证 Acc / %", "测试 Acc / %", "宏 F1 / %", "训练时间 / min"],
        rows,
        [4.7, 2.2, 2.7, 2.4, 2.0, 2.0],
        font_size=8.3,
        left_cols=(0,),
        caption_text="表 6　不同模型与训练策略的对比",
    )
    body(
        f"从架构看，ResNet-18 在强增强条件下比 SimpleCNN 高 {fmt_signed(stats['d_simple'])} 个百分点。"
        "SimpleCNN 的参数量只有 1.18 M，但四个阶段都使用普通卷积堆叠，深层梯度回传路径较长；"
        "ResNet-18 的残差连接改善了优化，使更深的网络在同样的 10,000 张样本上仍能学到更有判别力的特征。"
        "不过这一优势并非无条件：如果没有强增强和标签平滑，ResNet-18 的测试准确率只有 "
        f"{pct(stats['basic_acc'])}%，与 SimpleCNN 的差距缩小到 {abs(stats['basic_acc'] - stats['simple_acc']) * 100:.2f} 个百分点，"
        "说明模型容量本身并不能自动转化为小样本泛化能力。"
    )
    body(
        f"从增强与正则化看，强增强 + 标签平滑比基础增强高 {fmt_signed(stats['d_basic'])} 个百分点，"
        f"其中标签平滑单独贡献约 {fmt_signed(stats['d_nols'])} 个百分点。"
        "强增强让模型在训练中见到更多位置、颜色和遮挡变化，标签平滑则抑制了过度自信的 logit；"
        "两者结合使验证曲线在后半程仍能缓慢上升。与此同时，强增强也让训练时间略有增加，"
        "并让前 20 个 epoch 的收敛变慢，这是正则化强度提高的常见代价。"
    )
    body(
        "综合来看，本文的实验支持三点结论：第一，在小样本条件下，残差结构本身并不能保证更好的泛化，"
        "必须与合适的正则化和训练策略配合；第二，强增强与标签平滑的组合在基础增强之上带来了 "
        f"{fmt_signed(stats['d_basic'])} 个百分点的提升，其中标签平滑单独贡献约 "
        f"{fmt_signed(stats['d_nols'])} 个百分点，收益是真实但有限的；第三，准确率之外，"
        "置信度校准和可解释性分析能够揭示模型在困难样本上的系统性失败，这些信息比单一准确率更有助于判断模型是否可靠。"
    )


def section_conclusion(stats):
    heading("6　结论", 1)
    body(
        "本文围绕小样本图像分类，以 CIFAR-10 为基础构建了 10,000 张训练、2,000 张验证、10,000 张测试的受控实验协议，"
        "并将 ResNet-18 改造为适合 32×32 输入的 ResNet-18-CIFAR。通过强数据增强、标签平滑、Dropout、权重衰减、"
        "余弦退火和 FP16 混合精度训练，模型在只使用官方训练集 20% 的条件下取得了 "
        f"{pct(stats['main_acc'])}% 的测试准确率、{pct(stats['main_f1'])}% 的宏平均 F1 和 "
        f"{pct(stats['main_top3'])}% 的 Top-3 准确率。与 SimpleCNN、基础增强 ResNet-18 和无标签平滑变体的对比表明，"
        "残差结构、强增强与标签平滑的组合能够有效改善小样本泛化，但模型仍然存在约 10.76% 的错误率和一定程度的过拟合。"
    )
    body(
        "可视化结果进一步揭示了模型的决策依据：t-SNE 显示深层特征具有中等的类间可分性（轮廓系数 0.530），"
        "猫/狗、鸟/飞机、汽车/卡车等相似类别在特征空间中存在重叠；混淆矩阵与高置信度错误样本说明，"
        "低分辨率、目标过小、遮挡和背景 shortcut 是主要失败原因；Grad-CAM 则显示正确样本的注意力通常落在目标主体上，"
        "错误样本更容易被背景或局部纹理误导。ECE 为 0.058，说明模型在整体上仍偏过度自信，"
        "实际部署时需要配合温度缩放或后验校准。"
    )
    body(
        "本文的局限主要有四方面：其一，只在一个数据集上验证，结论能否迁移到其他小样本数据集仍需实验；"
        "其二，每组配置只训练一次，未做多种子重复和显著性检验，差值可能受随机波动影响；"
        "其三，模型从随机初始化开始训练，没有使用预训练权重、自监督预训练或知识蒸馏，"
        "这些方法在极小样本下通常能带来更大的收益；其四，32×32 输入本身限制了细粒度判别能力，"
        "更高分辨率的输入或更强的局部特征建模可能进一步降低猫/狗等类别的混淆。"
    )
    body(
        "后续工作可以从三个方向展开：一是引入 mixup、CutMix 等数据混合策略[11]和多种子重复实验，"
        "更严谨地估计不同正则化方法的方差与置信区间；二是尝试轻量级 Transformer 或 ConvNeXt 结构，"
        "在相同数据协议下比较归纳偏置的影响；三是结合自监督预训练、迁移学习和温度缩放，"
        "在更少标注样本的条件下同时提升准确率与置信度校准。"
    )


def references():
    heading("参考文献", 1)
    refs = [
        "[1] Krizhevsky A. Learning multiple layers of features from tiny images[R]. Toronto: University of Toronto, 2009.",
        "[2] He K, Zhang X, Ren S, et al. Deep residual learning for image recognition[C]//Proceedings of the IEEE Conference on Computer Vision and Pattern Recognition (CVPR). 2016: 770-778.",
        "[3] Ioffe S, Szegedy C. Batch normalization: Accelerating deep network training by reducing internal covariate shift[C]//Proceedings of the 32nd International Conference on Machine Learning (ICML). 2015: 448-456.",
        "[4] Srivastava N, Hinton G, Krizhevsky A, et al. Dropout: A simple way to prevent neural networks from overfitting[J]. Journal of Machine Learning Research, 2014, 15(1): 1929-1958.",
        "[5] Kingma D P, Ba J. Adam: A method for stochastic optimization[C]//International Conference on Learning Representations (ICLR). 2015.",
        "[6] Loshchilov I, Hutter F. SGDR: Stochastic gradient descent with warm restarts[C]//International Conference on Learning Representations (ICLR). 2017.",
        "[7] Szegedy C, Vanhoucke V, Ioffe S, et al. Rethinking the Inception architecture for computer vision[C]//Proceedings of the IEEE Conference on Computer Vision and Pattern Recognition (CVPR). 2016: 2818-2826.",
        "[8] Shorten C, Khoshgoftaar T M. A survey on image data augmentation for deep learning[J]. Journal of Big Data, 2019, 6: 60.",
        "[9] Selvaraju R R, Cogswell M, Das A, et al. Grad-CAM: Visual explanations from deep networks via gradient-based localization[C]//Proceedings of the IEEE International Conference on Computer Vision (ICCV). 2017: 618-626.",
        "[10] Paszke A, Gross S, Massa F, et al. PyTorch: An imperative style, high-performance deep learning library[C]//Advances in Neural Information Processing Systems (NeurIPS). 2019: 8024-8035.",
        "[11] Zhang H, Cisse M, Dauphin Y N, et al. mixup: Beyond empirical risk minimization[C]//International Conference on Learning Representations (ICLR). 2018.",
        "[12] He K, Zhang X, Ren S, et al. Identity mappings in deep residual networks[C]//European Conference on Computer Vision (ECCV). 2016: 630-645.",
    ]
    for ref in refs:
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.left_indent = Cm(0.72)
        pf.first_line_indent = Cm(-0.72)
        pf.line_spacing = 1.10
        pf.space_after = Pt(1)
        pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        r = p.add_run(ref)
        set_run_font(r, size=9.0, east=BODY_FONT)


def appendix():
    doc.add_page_break()
    heading("附录 A　关键代码截图", 1)
    body(
        "本附录给出数据增强、残差基本块、训练循环和 Grad-CAM 四段关键代码的截图。完整工程还包含数据准备、"
        "模型定义、评估、绘图和报告生成脚本，均保存在提交目录的 src/ 下；每段代码的左侧行号与源文件一致，"
        "便于与正文中的方法描述对照。"
    )
    items = [
        ("code01_data.png", "图 A1　数据增强管线（src/data.py，第 74—99 行）",
         "强增强由随机裁剪、水平翻转、颜色抖动和随机擦除组成；验证/测试只做 ToDtype 和 Normalize。"),
        ("code02_model.png", "图 A2　残差基本块（src/models.py，第 9—32 行）",
         "主路径为两个 3×3 卷积 + BN，捷径在维度变化时使用 1×1 卷积投影，最后相加并 ReLU。"),
        ("code03_train.png", "图 A3　训练循环（src/train.py，第 183—203 行）",
         "使用 FP16 自动混合精度、GradScaler、梯度裁剪和余弦退火；每个 epoch 结束后在验证集上评估并保存最佳模型。"),
        ("code04_gradcam.png", "图 A4　Grad-CAM 实现（src/visualize_results.py，第 191—215 行）",
         "通过前向/反向 hook 获取最后一层卷积的激活与梯度，计算通道加权激活图并归一化到 [0,1]。"),
    ]
    for fname, cap, note in items:
        picture(FIG / fname, 15.3, cap, cap_before=10, cap_after=3)
        body(note, indent=False, size=9.5, color=GRAY, line_spacing=1.25, space_after=8)


def count_chinese(text):
    return len(re.findall(r"[\u4e00-\u9fff]", text))


def build():
    global doc
    stats = load_stats()
    doc = Document()
    set_section_page(doc.sections[0])
    # Normal style
    normal = doc.styles["Normal"]
    normal.font.name = LATIN_FONT
    normal.font.size = Pt(12)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), BODY_FONT)
    normal.paragraph_format.line_spacing = 1.45
    normal.paragraph_format.space_after = Pt(0)
    # Heading style placeholders (actual run formatting is set per paragraph)
    for level in (1, 2, 3):
        st = doc.styles[f"Heading {level}"]
        st.font.name = LATIN_FONT
        st.element.rPr.rFonts.set(qn("w:eastAsia"), HEAD_FONT)
        st.font.color.rgb = NAVY
        st.font.bold = True

    doc.core_properties.title = "基于残差卷积网络的小样本图像分类研究——以 CIFAR-10 子集为例"
    doc.core_properties.author = "深度学习课程期中作业"
    doc.core_properties.subject = "CIFAR-10 小样本图像分类实验报告"
    doc.core_properties.comments = "ResNet-18-CIFAR, strong augmentation, label smoothing, Grad-CAM"

    cover(stats)
    body_section = doc.add_section(WD_SECTION.NEW_PAGE)
    set_section_page(body_section)
    page_number_start(body_section, 1)
    add_header_footer(body_section)

    abstract(stats)
    section_intro(stats)
    section_method(stats)
    section_environment(stats)
    section_results(stats)
    section_conclusion(stats)
    references()
    appendix()

    # update fields when opened
    settings = doc.settings.element
    update = OxmlElement("w:updateFields")
    update.set(qn("w:val"), "true")
    settings.append(update)

    doc.save(OUT_DOCX)

    # Word count of the main narrative (abstract through conclusion, excluding tables/captions).
    texts = []
    capture = False
    for p in doc.paragraphs:
        t = p.text.strip()
        if t.startswith("摘"):
            capture = True
        if t == "参考文献":
            capture = False
        if capture and t:
            texts.append(t)
    all_text = "".join(texts)
    cn = count_chinese(all_text)
    meta = {
        "chinese_characters": cn,
        "total_characters": len(re.sub(r"\s", "", all_text)),
        "paragraphs": len([t for t in texts if len(t) > 20]),
    }
    (ROOT / "report" / "report_meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print("saved", OUT_DOCX)
    print("word count:", meta)


if __name__ == "__main__":
    build()
