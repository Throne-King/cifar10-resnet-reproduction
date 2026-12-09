"""Render equations as transparent images for the DOCX report."""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "report" / "assets"
OUT.mkdir(parents=True, exist_ok=True)
plt.rcParams["mathtext.fontset"] = "stix"
plt.rcParams["font.family"] = "STIXGeneral"

FORMULAS = {
    "formula_loss.png": (
        r"$\mathcal{L}_{\mathrm{LS}}=-\frac{1}{N}\sum_{i=1}^{N}\;\sum_{c=1}^{C}"
        r"\left[(1-\epsilon)\,y_{i,c}+\frac{\epsilon}{C}\right]\log p_{i,c}$",
        8.8, 1.1,
    ),
    "formula_residual.png": (
        r"$\mathbf{y}=\mathcal{F}\left(\mathbf{x},\{W_i\}\right)+\mathbf{x}$"
        "\n"
        r"$\mathbf{x}\in\mathbb{R}^{C\times H\times W}$",
        7.2, 1.55,
    ),
    "formula_cosine.png": (
        r"$\eta_t=\eta_{\min}+\frac{1}{2}\left(\eta_{\max}-\eta_{\min}\right)"
        r"\left(1+\cos\frac{\pi t}{T}\right)$",
        9.0, 1.15,
    ),
}

for name, (tex, w, h) in FORMULAS.items():
    fig = plt.figure(figsize=(w, h), facecolor="none")
    if "\n" in tex:
        first, second = tex.split("\n", 1)
        fig.text(0.5, 0.70, first, ha="center", va="center", fontsize=21, color="#111111")
        fig.text(0.5, 0.26, second, ha="center", va="center", fontsize=21, color="#111111")
    else:
        fig.text(0.5, 0.5, tex, ha="center", va="center", fontsize=21, color="#111111")
    fig.savefig(OUT / name, dpi=320, transparent=True, bbox_inches="tight", pad_inches=0.14)
    plt.close(fig)
    print("saved", OUT / name)
