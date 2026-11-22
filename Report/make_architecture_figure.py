from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

OUT = Path(__file__).resolve().parent / "screenshots" / "architecture.png"
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})


def box(ax, x, y, w, h, title, body, color):
    filled = color is not None
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                facecolor=color if filled else "white", edgecolor=color if filled else INK2, linewidth=1.2))
    text_color = "white" if filled else INK
    ax.text(x, y + h / 2 - 0.16, title, ha="center", va="top", fontsize=9, fontweight="bold", color=text_color)
    ax.text(x, y + h / 2 - 0.46, body, ha="center", va="top", fontsize=7.4, color=text_color, linespacing=1.35)


def arrow(ax, start, end, label=None, offset=(0, 0.12)):
    ax.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=12, color=INK2, linewidth=1.2))
    if label:
        ax.text((start[0] + end[0]) / 2 + offset[0], (start[1] + end[1]) / 2 + offset[1], label, ha="center",
                va="bottom", fontsize=7.2, color=INK2)


fig, ax = plt.subplots(figsize=(11.5, 4.9), dpi=200)
ax.set_xlim(0, 11.5)
ax.set_ylim(0, 4.9)
ax.axis("off")
top, low = 3.55, 1.25
box(ax, 0.85, top, 1.5, 1.35, "Question", "typed by the user\nin the Streamlit app", None)
box(ax, 2.75, top, 1.9, 1.35, "Entity linking", "labels + skos:altLabel\nIDF-weighted word match\nscore >= 0.6", BLUE)
box(ax, 4.95, top, 2.1, 1.35, "SPARQL retrieval", "facts of each linked entity\nrun with inference on and off\n-> explicit / inferred", BLUE)
box(ax, 7.2, top, 2.0, 1.35, "Grounded context", "numbered facts [F1..]\nreasoning results [P1..]\nwording + source URLs", None)
box(ax, 9.3, top, 1.8, 1.35, "Gemini", "temperature 0\ncite IDs, no outside facts,\nsay what is missing", AQUA)
box(ax, 10.75, low + 1.05, 1.3, 1.6, "Answer", "generated text\n+ cited evidence\n(explicit / inferred)\n+ official sources", None)
box(ax, 4.95, low, 2.1, 1.35, "GraphDB", "repository civicpath-isb\nOWL2-RL ruleset\n2,156 explicit + 3,536 inferred", BLUE)
box(ax, 7.2, low, 2.0, 1.35, "Multi-hop reasoner", "Option C path search:\nchains, citizen plans,\ndependents, authorities", ORANGE)
box(ax, 2.75, low, 2.15, 1.35, "Insufficient evidence", "nothing linked or retrieved:\nfixed reply, no LLM call", None)
arrow(ax, (1.6, top), (1.8, top))
arrow(ax, (3.7, top), (3.9, top))
arrow(ax, (6.0, top), (6.2, top))
arrow(ax, (8.2, top), (8.4, top))
arrow(ax, (10.2, top - 0.25), (10.55, low + 1.85))
arrow(ax, (4.95, low + 0.675), (4.95, top - 0.675), "SPARQL", offset=(0.42, -0.1))
arrow(ax, (6.0, low), (6.2, low))
arrow(ax, (7.2, low + 0.675), (7.2, top - 0.675), "paths", offset=(0.32, -0.1))
arrow(ax, (2.75, top - 0.675), (2.75, low + 0.675), "no match", offset=(0.42, -0.1))
ax.text(0.1, 4.75, "CivicPath-ISB: question answering grounded in the knowledge graph", fontsize=11, color=INK, va="top")
OUT.parent.mkdir(exist_ok=True)
fig.savefig(OUT, bbox_inches="tight", facecolor="white")
print("written", OUT)
