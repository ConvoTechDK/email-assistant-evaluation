"""Figures for the results chapter: threshold curve and architecture diagram."""
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
TEXT, TEXT2, GRID = "#191919", "#666666", "#dddddd"
plt.rcParams.update({"font.family": "serif", "font.size": 9, "axes.edgecolor": TEXT2,
                     "axes.labelcolor": TEXT, "xtick.color": TEXT2, "ytick.color": TEXT2,
                     "text.color": TEXT, "pdf.fonttype": 42})
OUT = "results/figures/"

# ---- threshold curve --------------------------------------------------------
tables = json.load(open("results/tables.json"))
curve = tables["threshold_curve"]
frac = lambda s: 100 * int(s.split("/")[0]) / int(s.split("/")[1].split()[0])
labels = [r[0] for r in curve]
xs = [float(t) if t != "never" else 1.0 for t in labels]
auto = [frac(r[1]) for r in curve]
hum = [frac(r[2]) for r in curve]
rev_hum = [frac(r[3]) for r in curve]

fig, ax = plt.subplots(figsize=(5.2, 2.9))
for ys, c, name in [(auto, BLUE, "Answered automatically"),
                    (rev_hum, ORANGE, "Automated although intended for review or a person"),
                    (hum, AQUA, "Automated although intended for a person")]:
    ax.plot(xs, ys, color=c, lw=2, marker="o", ms=4, label=name)
    ax.annotate(f"{ys[0]:.0f}%", (xs[0], ys[0]), xytext=(-4, 4), textcoords="offset points",
                ha="right", fontsize=8, color=TEXT)
ax.axvline(0.85, color=GRID, lw=1, ls="--", zorder=0)
ax.text(0.853, 50, "production\nthreshold", fontsize=7.5, color=TEXT2, va="top")
ax.set_xticks(xs); ax.set_xticklabels(labels)
ax.set_xlabel("Confidence threshold for automatic reply")
ax.set_ylabel("Share of the 153 test emails (%)")
ax.set_ylim(0, 45); ax.set_xlim(0.68, 1.02)
ax.grid(axis="y", color=GRID, lw=0.6); ax.set_axisbelow(True)
for s in ("top", "right"): ax.spines[s].set_visible(False)
ax.legend(frameon=False, fontsize=7.5, loc="upper right")
fig.tight_layout()
fig.savefig(OUT + "threshold_curve.pdf"); fig.savefig(OUT + "threshold_curve.png", dpi=160)

# ---- architecture diagram ---------------------------------------------------
import textwrap
fig, ax = plt.subplots(figsize=(9.0, 5.0)); ax.set_xlim(0, 100); ax.set_ylim(0, 60); ax.axis("off")

def box(x0, y0, x1, y1, title, sub="", fc="#f3f6fb", ec=BLUE):
    ax.add_patch(FancyBboxPatch((x0, y0), x1 - x0, y1 - y0, boxstyle="round,pad=0.3,rounding_size=1.0",
                                fc=fc, ec=ec, lw=1.1))
    cx = (x0 + x1) / 2
    lines = textwrap.wrap(sub, int((x1 - x0) * 1.2)) if sub else []
    ax.text(cx, y1 - 2.6, title, ha="center", va="center", fontsize=8, fontweight="bold", color=TEXT)
    if lines:
        ax.text(cx, y1 - 5.0, "\n".join(lines), ha="center", va="top", fontsize=6.9, color=TEXT2, linespacing=1.25)

def arrow(pts, label="", style="-|>", ls="-", lx=None, ly=None):
    for a, b in zip(pts[:-1], pts[1:]):
        last = b is pts[-1]
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle=style if last else "-", mutation_scale=10,
                                     color=TEXT2, lw=1.1, ls=ls, shrinkA=0, shrinkB=0))
    if label:
        ax.text(lx, ly, label, ha="center", fontsize=7.2, color=TEXT2)

box(2, 42, 14.5, 54, "Inbox", "IMAP or Microsoft 365")
box(17.5, 42, 34, 54, "Triage", "GPT-5 mini: lane, sentiment, urgency, confidence")
box(39.5, 42, 72, 54, "Draft generator", "GPT-6.2 Sol answers only from the passages and writes [MANGLER INFO] where none fit")
box(40, 24, 55.5, 35, "Knowledge base", "hybrid search, reranking")
box(56.5, 24, 72, 35, "Style material", "tone profile, style examples")
box(75, 47, 97, 58, "Sent automatically", "lane auto and confidence at or above the threshold", fc="#eef8f4", ec=AQUA)
box(75, 24, 97, 42, "Draft for review", "dashboard inbox with the retrieved sources, or drafts folder in the mail client; approve, edit or dismiss", fc="#fff4ee", ec=ORANGE)
box(75, 2, 97, 11, "Handled by a person", "no draft is generated", fc="#f4f4f4", ec=TEXT2)

arrow([(14.5, 48), (17.5, 48)])
arrow([(34, 48), (39.5, 48)]); ax.text(36.75, 49.0, "auto or\nreview", ha="center", va="bottom", fontsize=6, color=TEXT2)
arrow([(25.75, 42), (25.75, 6.5), (75, 6.5)], "lane human", lx=52, ly=7.8)
arrow([(47.75, 35), (47.75, 42)]); arrow([(64.25, 35), (64.25, 42)])
arrow([(72, 51), (75, 53.5)]); arrow([(72, 45), (75, 37)])
arrow([(86, 24), (86, 18), (64.25, 18), (64.25, 24)], ls=(0, (2, 2)),
      label="edits stored as examples for future drafts", lx=74.5, ly=15.2)
arrow([(97, 33), (99, 33), (99, 52.5), (97, 52.5)], ls=(0, (2, 2)))
ax.text(99.8, 43, "sent", fontsize=7, color=TEXT2, rotation=90, va="center")
fig.savefig(OUT + "architecture.pdf", bbox_inches="tight"); fig.savefig(OUT + "architecture.png", dpi=160, bbox_inches="tight")
print("ok")
