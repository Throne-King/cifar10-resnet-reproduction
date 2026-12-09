"""Render key source-code excerpts as IDE-style screenshots for the report."""
from __future__ import annotations

import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
OUT = ROOT / "outputs" / "figures"
OUT.mkdir(exist_ok=True)

FONT_PATH = "C:/Windows/Fonts/consola.ttf"
FONT_BOLD = "C:/Windows/Fonts/consolab.ttf"

BG = "#1E1E1E"
BAR = "#2D2D30"
TAB = "#3C3C3C"
FG = "#D4D4D4"
LINE_NO = "#858585"
COLORS = {
    "keyword": "#C586C0",
    "string": "#CE9178",
    "comment": "#6A9955",
    "number": "#B5CEA8",
    "call": "#DCDCAA",
    "attr": "#9CDCFE",
    "self": "#569CD6",
    "decorator": "#DCDCAA",
}

TOKEN_RE = re.compile(r"""
    (?P<comment>\#.*$)
  | (?P<string>[frb]?"(?:\\.|[^"\\])*"|[frb]?'(?:\\.|[^'\\])*')
  | (?P<decorator>@[A-Za-z_]\w*)
  | (?P<keyword>\b(?:def|class|return|if|elif|else|for|in|while|with|as|import|from|try|finally|raise|lambda|and|or|not|is|None|True|False|pass|break|continue|yield|global|nonlocal|assert|del|async|await)\b)
  | (?P<number>\b\d+(?:\.\d+)?\b)
  | (?P<call>\b[A-Za-z_]\w*(?=\())
  | (?P<attr>(?<=\.)[A-Za-z_]\w*)
  | (?P<self>\bself\b)
""", re.VERBOSE)


def line_colors(line: str):
    colors = [FG] * len(line)
    for m in TOKEN_RE.finditer(line):
        kind = m.lastgroup
        for i in range(m.start(), m.end()):
            colors[i] = COLORS[kind]
    return colors


def read_lines(path: Path, start: int, end: int):
    lines = path.read_text(encoding="utf-8").splitlines()
    return [(i, lines[i - 1]) for i in range(start, end + 1)]


def render(lines, filename, out_name, highlight=(), heading="", width_chars=None):
    font = ImageFont.truetype(FONT_PATH, 21)
    bold = ImageFont.truetype(FONT_BOLD, 19)
    small = ImageFont.truetype(FONT_PATH, 13)
    char_w = font.getlength("M")
    max_chars = width_chars or max(len(s.expandtabs(4)) for _, s in lines)
    code_w = int(max_chars * char_w) + 110
    line_h = 31
    top_h = 62
    bottom_h = 28
    width = max(980, code_w)
    height = top_h + line_h * len(lines) + bottom_h + 18

    img = Image.new("RGB", (width, height), BG)
    d = ImageDraw.Draw(img)
    # window chrome
    d.rectangle([0, 0, width, top_h], fill=BAR)
    for i, c in enumerate(["#FF5F57", "#FEBC2E", "#28C840"]):
        x = 20 + i * 22
        d.ellipse([x, 22, x + 12, 34], fill=c)
    tab_w = int(d.textlength(filename, font=small)) + 34
    d.rounded_rectangle([110, 10, min(width - 180, 110 + tab_w), 52], radius=7, fill=TAB)
    d.text((124, 20), filename, font=small, fill="#E8E8E8")
    if heading:
        tw = d.textlength(heading, font=small)
        d.text((width - tw - 24, 22), heading, font=small, fill="#B9B9B9")
    d.line([0, top_h, width, top_h], fill="#464646")

    x_text = 78
    for k, (ln, text) in enumerate(lines):
        y = top_h + 10 + k * line_h
        if ln in highlight:
            d.rectangle([x_text - 12, y - 1, width - 16, y + line_h - 4], fill="#264F78")
        ln_str = str(ln)
        lw = d.textlength(ln_str, font=small)
        d.text((x_text - 22 - lw, y + 5), ln_str, font=small, fill=LINE_NO)
        text = text.expandtabs(4)
        colors = line_colors(text)
        # Draw contiguous runs of equal color to reduce draw calls.
        i = 0
        while i < len(text):
            j = i + 1
            while j < len(text) and colors[j] == colors[i]:
                j += 1
            d.text((x_text + i * char_w, y), text[i:j], font=font, fill=colors[i])
            i = j

    # status bar
    d.rectangle([0, height - bottom_h, width, height], fill="#007ACC")
    d.text((14, height - bottom_h + 5), "Python 3.10  ·  PyTorch 2.11  ·  CUDA 12.8", font=small, fill="white")
    tag = "CIFAR-10-Small / ResNet-18"
    tw = d.textlength(tag, font=small)
    d.text((width - tw - 16, height - bottom_h + 5), tag, font=small, fill="white")

    img.save(OUT / out_name)
    print("saved", OUT / out_name, img.size)


def main():
    render(
        read_lines(SRC / "data.py", 74, 99),
        "data.py - augmentation pipeline",
        "code01_data.png",
        highlight=set(range(88, 96)),
        heading="KEY CODE 1 / DATA",
    )
    render(
        read_lines(SRC / "models.py", 9, 32),
        "models.py - residual block",
        "code02_model.png",
        highlight=set(range(28, 33)),
        heading="KEY CODE 2 / MODEL",
    )
    render(
        read_lines(SRC / "train.py", 183, 203),
        "train.py - training loop",
        "code03_train.png",
        highlight=set(range(187, 197)),
        heading="KEY CODE 3 / TRAIN",
    )
    render(
        read_lines(SRC / "visualize_results.py", 191, 215),
        "visualize_results.py - Grad-CAM",
        "code04_gradcam.png",
        highlight=set(range(202, 214)),
        heading="KEY CODE 4 / XAI",
    )


if __name__ == "__main__":
    main()
