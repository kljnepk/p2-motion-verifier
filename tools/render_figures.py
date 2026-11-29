"""Render the README schematic and the two synthetic controls. Optional: matplotlib."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Ellipse, FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "docs" / "figures"
INK = "#17383D"
MUTED = "#445F63"
TEAL = "#006A61"
CLAY = "#A34524"
SLATE = "#DCE5E5"
PAPER = "#F7FAF8"
WHITE = "#FFFFFF"


def canvas(width, height):
    fig = plt.figure(figsize=(width/80, height/80), facecolor=PAPER)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set(xlim=(0, width), ylim=(height, 0), aspect="equal")
    ax.axis("off")
    return fig, ax


def label(ax, x, y, s, size=13, color=INK, weight="normal", align="left"):
    ax.text(x, y, s, fontsize=size, color=color, fontfamily="DejaVu Sans",
            fontweight=weight, horizontalalignment=align, verticalalignment="center")


def line(ax, points, color=INK, width=1.5):
    ax.plot(*zip(*points), color=color, linewidth=width, solid_capstyle="round")


def box(ax, x, y, width, height, fill=WHITE, stroke=INK, radius=5):
    ax.add_patch(FancyBboxPatch((x, y), width, height, boxstyle=f"round,pad=0,rounding_size={radius}",
                                facecolor=fill, edgecolor=stroke, linewidth=1.4))


def oval(ax, x, y, w, h, fill, edge=INK):
    ax.add_patch(Ellipse((x, y), w, h, facecolor=fill, edgecolor=edge, linewidth=1.4))


def arrow(ax, x1, y1, x2, y2, color=INK):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=13,
                                 linewidth=1.6, color=color, shrinkA=0, shrinkB=0))


def save(fig, name):
    DEST.mkdir(exist_ok=True)
    fig.savefig(DEST / name, dpi=170, facecolor=PAPER)
    plt.close(fig)


def measurement_path():
    fig, ax = canvas(760, 328)
    label(ax, 25, 112, "Approved move", 13, weight="bold")
    arrow(ax, 160, 112, 226, 112)
    label(ax, 294, 31, "Drive + motor", 14, weight="bold", align="center")
    label(ax, 492, 31, "Load", 14, weight="bold", align="center")
    label(ax, 637, 31, "Encoder", 14, weight="bold", align="center")

    # One shaft with a coupling, a mechanical load and a separate output encoder.
    box(ax, 327, 102, 311, 8, "#C3D0D0", radius=1)
    for x in (388, 401):
        box(ax, x, 94, 12, 24, "#E4EBE8", radius=1)
    oval(ax, 481, 106, 33, 83, "#B9C9C7")
    ax.add_patch(Rectangle((481, 64.5), 14, 83, color="#B9C9C7", linewidth=0))
    for y in (64.5, 147.5):
        line(ax, [(481,y),(495,y)])
    oval(ax, 495, 106, 33, 83, "#E8EEEB")
    oval(ax, 495, 106, 12, 28, "#C3D2D0")
    oval(ax, 495, 106, 5, 10, WHITE)
    for x in (483, 490):
        line(ax, [(x,69),(x,143)], color="#839A98", width=.7)
    for x in (242, 317):
        ax.add_patch(Polygon([(x,129),(x+12,129),(x+17,144),(x-5,144)],
                             closed=True, facecolor="#D6E0DE", edgecolor=INK, linewidth=1.2))
    box(ax, 235, 81, 98, 54, "#E4ECE8", radius=9)
    for y in (92, 100, 108, 116, 124):
        line(ax, [(244,y),(312,y)], color="#819A96", width=1.1)
    oval(ax, 332, 108, 25, 56, "#CAD9D5")
    oval(ax, 336, 108, 11, 30, "#E4ECE8")
    box(ax, 264, 68, 26, 13, WHITE, radius=2)
    line(ax, [(267,69),(267,64),(285,64),(285,69)], width=1.2)
    box(ax, 610, 84, 48, 43, "#E5EBE9", radius=4)
    oval(ax, 616, 105.5, 13, 41, "#CDDBD8")
    line(ax, [(630,94),(642,94),(642,101),(648,101)], color=MUTED, width=1)
    for x in (633,639,645):
        line(ax, [(x,114),(x,119)], color=MUTED, width=.9)

    line(ax, [(264,74),(218,74),(218,165)], color=TEAL, width=1.6)
    line(ax, [(658,106),(697,106),(697,153),(563,153),(563,165)], color=CLAY, width=1.6)
    for x,y,c in [(264,74,TEAL),(658,106,CLAY)]:
        ax.add_patch(Circle((x,y),2.7,facecolor=c,edgecolor=c))
    label(ax, 218, 183, "E  ·  Measured current", 14, TEAL, "bold", "center")
    label(ax, 563, 183, "W  ·  Load-side motion", 14, CLAY, "bold", "center")
    arrow(ax, 218, 199, 218, 218, TEAL)
    arrow(ax, 563, 199, 563, 218, CLAY)
    box(ax, 79, 221, 278, 52, "#E1F0EA", TEAL)
    label(ax, 218, 239, "Score the pair", 14, TEAL, "bold", "center")
    label(ax, 218, 257, "Frozen model for this condition", 11.2, MUTED, align="center")
    box(ax, 445, 221, 236, 52, "#FFF6EF", CLAY)
    label(ax, 563, 239, "Bind W once", 14, CLAY, "bold", "center")
    label(ax, 563, 257, "One record for this execution", 11.2, MUTED, align="center")
    arrow(ax, 444, 247, 359, 247, CLAY)
    line(ax, [(218,274),(218,301),(241,301)], color=TEAL, width=1.5)
    label(ax, 251, 301, "Accept  /  Reject  /  Unable to verify", 12.5, INK, "bold")
    save(fig, "one-axis.png")


def qualification():
    summary = json.loads((ROOT/"examples"/"expected_demo.json").read_text())
    fig, ax = canvas(760, 207)
    label(ax, 25, 27, "Synthetic controls", 17, weight="bold")
    totals = {summary[key]["total"] for key in ("coupled", "null")}
    if len(totals) != 1:
        raise ValueError("the comparison requires equal trial counts")
    per_condition = totals.pop()
    label(ax, 735, 27, f"{per_condition} genuine moves per condition", 11.5, MUTED, align="right")
    line(ax, [(25,48),(735,48)], "#CBD8D4", .8)
    outcomes = [("ACCEPT", "Accepted", TEAL, WHITE), ("REJECT", "Rejected", CLAY, WHITE),
                ("UNVERIFIABLE", "Unable to verify", SLATE, INK)]
    for y, name, key in [(79,"Linked signals","coupled"),(126,"Independent signals","null")]:
        label(ax, 25, y, name, 13.3, weight="bold")
        counts = summary[key]["qualified_decisions"]
        if sum(counts.values()) != per_condition:
            raise ValueError("decision totals do not match")
        x = 249
        for outcome, _, fill, foreground in outcomes:
            n = counts[outcome]
            if n:
                width = 486*n/per_condition
                ax.add_patch(Rectangle((x,y-14),width,28,facecolor=fill,edgecolor=PAPER,linewidth=.8))
                label(ax, x+width/2, y, str(n), 13, foreground, "bold", "center")
                x += width
    for x, (_, name, fill, _) in zip((250,397,528), outcomes):
        ax.add_patch(Rectangle((x,169),13,13,edgecolor=MUTED if fill==SLATE else fill,
                               facecolor=fill,linewidth=.75))
        label(ax, x+21, 175.5, name, 11.4)
    save(fig, "qualification.png")


if __name__ == "__main__":
    measurement_path()
    qualification()
