"""Draws the chart for the write-up and the paper from results.json. Needs matplotlib.

  python research/chart.py
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
C = json.loads((HERE / "results.json").read_text())["curve"]
X, STRONG, REAL = C["learned"], C["strong"], C["realistic"]
INK, SOFT, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]
f, ax = plt.subplots(figsize=(8.4, 4.9), dpi=170, facecolor="white")
for y, c, name in ((REAL, "#257de0", "Realistic player"), (STRONG, "#f47230", "Strong player")):
    ax.plot(X, y, color=c, lw=2, marker="o", ms=6.5, mec="white", mew=1.5, clip_on=False, zorder=3)
    ax.text(270, y[-1], f"{name}\n{y[-1]:.2f}", va="center", fontsize=10.5, color=INK, linespacing=1.3)
    ax.text(-5, y[0], f"{y[0]:.2f}", va="center", ha="right", fontsize=10, color=INK)
ax.annotate(f"CRANE, then SPILT:\n{REAL[2]:.2f} after two words", (2, REAL[2]), (26, 4.21), fontsize=10, color=INK, va="center", bbox=dict(fc="white", ec="none", pad=2),
            arrowprops=dict(arrowstyle="-", color=SOFT, lw=.8, shrinkB=6))
ax.annotate(f"{STRONG[2]:.2f} after two words", (2, STRONG[2]), (26, 3.755), fontsize=10, color=INK, va="center", bbox=dict(fc="white", ec="none", pad=2),
            arrowprops=dict(arrowstyle="-", color=SOFT, lw=.8, shrinkB=6))
ax.set(xlim=(0, 263), ylim=(3.38, 4.45), xticks=[0, 50, 100, 150, 200, 250], yticks=[3.4, 3.6, 3.8, 4.0, 4.2, 4.4])
ax.set_xlabel("Things memorised (words and rules)", color=SOFT, fontsize=10.5, labelpad=8)
ax.set_title("Average guesses per game (lower is better)", loc="left", x=-.09, color=INK, fontsize=12, pad=14)
ax.grid(axis="y", color=GRID, lw=.8); ax.set_axisbelow(True)
ax.tick_params(length=0, colors=SOFT, labelsize=10, pad=7); ax.tick_params(axis="y", pad=34)
for s in ax.spines.values(): s.set_visible(False)
f.text(.012, .012, "Simulated players. A lost game counts as 7 guesses. The axis starts at 3.4.", fontsize=8.5, color=SOFT)
f.subplots_adjust(left=.12, right=.82, top=.88, bottom=.17)
for path in ("writeup/curve.png", "paper/curve.pdf"):
    (HERE.parent / path).parent.mkdir(exist_ok=True)
    f.savefig(HERE.parent / path)
