"""Generate publication-ready vector figures for SafeSlack batch P01-r3.

SCI submission quality: tight bounding boxes, large legible type at final
printed size, restrained colorblind-safe palette, one idea per figure.
All empirical panels are computed from experiment CSVs.

Run from repository root:
    .venv/Scripts/python.exe paper/paper/batch02/figures/scripts/make_figures.py
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np

REPO = Path(__file__).resolve().parents[5]
FIG = Path(__file__).resolve().parents[1]
RUNS = REPO / "experiments" / "runs"

# Restrained, colorblind-safe palette (Okabe-Ito derived).
INK = "#111111"
MUTED = "#555555"
GRID = "#E4E7EC"
BLUE = "#0072B2"
ORANGE = "#E69F00"
GREEN = "#009E73"
RED = "#D55E00"
GREY = "#8A8F98"
FILL_B = "#DCEAF4"
FILL_O = "#FBE9C8"
FILL_G = "#D8F0E6"

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "font.size": 11,
    "axes.labelsize": 11,
    "axes.titlesize": 12,
    "xtick.labelsize": 10,
    "ytick.labelsize": 10,
    "legend.fontsize": 10,
    "figure.dpi": 300,
    "pdf.fonttype": 42,
    "axes.linewidth": 0.9,
    "axes.edgecolor": INK,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.color": GRID,
    "grid.linewidth": 0.6,
    "text.color": INK,
    "axes.labelcolor": INK,
    "xtick.color": INK,
    "ytick.color": INK,
})


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def save(fig, name: str) -> None:
    out = FIG / name
    fig.savefig(out, bbox_inches="tight", pad_inches=0.08, facecolor="white")
    plt.close(fig)
    print(f"  {name}: {out.stat().st_size} bytes")


# --------------------------------------------------------------- Figure 1
def figure1_architecture() -> None:
    """Graphical-abstract overview: real road network + model pipeline + outcome."""
    scene = json.loads((REPO / "web" / "assets" / "hk_scene.json").read_text(encoding="utf-8"))
    rows = [r for r in read_csv(RUNS / "2026-12-02_e7_baseline30" / "results.csv")
            if r["scenario"] not in ("S8", "S9") and r["algo"] in ("SafeSlack", "DistanceMin")]
    agg = defaultdict(list)
    for r in rows:
        agg[r["algo"]].append(float(r["frozen_15"]))

    fig = plt.figure(figsize=(11.0, 5.9))
    gs = fig.add_gridspec(2, 2, height_ratios=[0.62, 1.38],
                          width_ratios=[1.42, 1.0],
                          wspace=0.18, hspace=0.20,
                          left=0.05, right=0.98, top=0.91, bottom=0.07)

    # ---------------- top: four-stage lexicographic pipeline ----------------
    axs = fig.add_subplot(gs[0, :])
    axs.set_xlim(0, 10); axs.set_ylim(0, 4.0); axs.axis("off")

    def pill(x, y, w, h, title, body, fc, ec):
        axs.add_patch(FancyBboxPatch((x, y), w, h,
                                     boxstyle="round,pad=0.03,rounding_size=0.12",
                                     linewidth=1.2, edgecolor=ec, facecolor=fc, zorder=2))
        axs.text(x + w/2, y + h*0.66, title, ha="center", va="center",
                 fontsize=10, fontweight="bold", color=ec, zorder=3)
        axs.text(x + w/2, y + h*0.30, body, ha="center", va="center",
                 fontsize=9, color=INK, zorder=3, linespacing=1.3)

    stages = [
        ("1  Service", "maximize Q", FILL_B, BLUE),
        ("2  Robustness", "maximize Q_rob", "white", BLUE),
        ("3  Slack", "maximize M", FILL_B, BLUE),
        ("4  Aggregate", "maximize S", "white", BLUE),
    ]
    for i, (t, b, fc, ec) in enumerate(stages):
        x = 0.15 + i * 2.46
        pill(x, 1.30, 2.16, 1.55, t, b, fc, ec)
        if i:
            axs.add_patch(FancyArrowPatch((x - 0.30, 2.08), (x, 2.08),
                                          arrowstyle="-|>", mutation_scale=12,
                                          lw=1.4, color=ORANGE, zorder=1))
    axs.text(0.15, 3.55, "Lexicographic CP-SAT objectives (service first)",
             fontsize=11.5, fontweight="bold", ha="left")
    axs.text(0.15, 0.85, "one common feasible region: capacity / deadlines / directed reachability",
             fontsize=9, color=MUTED, ha="left", style="italic")

    # ---------------- bottom left: real road network ----------------
    axm = fig.add_subplot(gs[1, 0])
    style = {"primary": (MUTED, 0.9), "secondary": (GREY, 0.65),
             "tertiary": (GREY, 0.45), "trunk": (INK, 1.0),
             "residential": (GRID, 0.4), "unclassified": (GRID, 0.4),
             "service": (GRID, 0.3)}
    for road in scene["roads"]:
        pts = road.get("pts") or []
        if len(pts) < 2:
            continue
        col, lw = style.get(road.get("hw", ""), (GRID, 0.4))
        axm.plot([p[1] for p in pts], [p[0] for p in pts],
                 color=col, lw=lw, solid_capstyle="round", zorder=1)

    donors, recvs, base = scene["donors"], scene["receivers"], scene["base"]
    for d in donors[:4]:
        t = min(recvs, key=lambda r: (r["xy"][0]-d["xy"][0])**2 + (r["xy"][1]-d["xy"][1])**2)
        axm.annotate("", xy=(t["xy"][1], t["xy"][0]), xytext=(d["xy"][1], d["xy"][0]),
                     arrowprops=dict(arrowstyle="-|>", color=BLUE, lw=1.1, alpha=0.8,
                                     shrinkA=3, shrinkB=3), zorder=3)
    axm.scatter([d["xy"][1] for d in donors], [d["xy"][0] for d in donors],
                s=42, marker="s", color=BLUE, edgecolor="white", linewidth=0.8,
                label="donors", zorder=5)
    axm.scatter([r["xy"][1] for r in recvs], [r["xy"][0] for r in recvs],
                s=52, marker="^", color=RED, edgecolor="white", linewidth=0.8,
                label="receivers", zorder=5)
    axm.scatter([base[1]], [base[0]], s=150, marker="*", color=ORANGE,
                edgecolor=INK, linewidth=0.5, label="base", zorder=6)
    axm.set_title("Directed Hong Kong road network", fontsize=10.5, fontweight="bold", pad=6)
    axm.set_xticks([]); axm.set_yticks([])
    axm.legend(loc="lower left", fontsize=8, frameon=True, framealpha=0.92,
               edgecolor=GRID, handletextpad=0.3, borderpad=0.4)
    axm.grid(False)
    for s in axm.spines.values():
        s.set_visible(True); s.set_color(GRID); s.set_linewidth(0.8)
    axm.set_aspect(1 / np.cos(np.deg2rad(22.28)), adjustable="box")

    # ---------------- bottom right: outcome bars ----------------
    axr = fig.add_subplot(gs[1, 1])
    labels = ["SafeSlack", "DistanceMin"]
    vals = [np.mean(agg["SafeSlack"]), np.mean(agg["DistanceMin"])]
    bars = axr.bar(labels, vals, color=[BLUE, GREY], width=0.42,
                   edgecolor="white", linewidth=0.8)
    for b, v in zip(bars, vals):
        axr.text(b.get_x() + b.get_width()/2, v + 3, f"{v:.1f}",
                 ha="center", fontsize=10, fontweight="bold", color=INK)
    axr.set_ylabel("Frozen retention (+15 min)", fontsize=9.5)
    axr.set_ylim(0, max(vals) * 1.22)
    axr.tick_params(axis="x", labelsize=9.5)
    axr.tick_params(axis="y", labelsize=8.5)
    axr.grid(axis="y", alpha=0.45); axr.grid(axis="x", alpha=0)
    axr.set_title("Same nominal delivery, different resilience",
                  fontsize=10, fontweight="bold", pad=6, loc="left")

    fig.suptitle("SafeSlack: optimizing effective slack for robust food-relief dispatch",
                 fontsize=14, fontweight="bold", y=0.985)

    save(fig, "figure1_architecture.pdf")

# --------------------------------------------------------------- Figure 2
def figure2_slack_definition() -> None:
    fig, ax = plt.subplots(figsize=(9.2, 3.6))
    ax.set_xlim(-4, 112)
    ax.set_ylim(-1.15, 3.05)
    ax.axis("off")

    handoff, donor, recv, vend, vret = 42.0, 78.0, 64.0, 96.0, 71.0
    slack = recv - handoff

    ax.text(-4, 2.82, "Effective slack is the tightest residual margin",
            fontsize=14, fontweight="bold", ha="left")

    ax.annotate("", xy=(108, 0), xytext=(0, 0),
                arrowprops=dict(arrowstyle="-|>", lw=1.3, color=INK,
                                mutation_scale=13))
    ax.text(109, 0, "time", va="center", fontsize=10)

    marks = [(handoff, "handoff", BLUE, 1.02),
             (recv, "receiver closing", RED, 1.02),
             (donor, "donor deadline", MUTED, 0.62),
             (vend, "vehicle shift end", MUTED, 0.62)]
    for x, lab, col, y in marks:
        ax.plot([x, x], [-0.12, 0.94], color=col, lw=1.1,
                ls="--" if col is MUTED else "-")
        ax.text(x, y, lab, ha="center", va="bottom", fontsize=9.5, color=col)

    ax.plot([0, handoff], [0.35, 0.35], color=BLUE, lw=4,
            solid_capstyle="round", zorder=3)
    ax.scatter([0, handoff], [0.35, 0.35], s=42, color=BLUE, zorder=4)
    ax.text(handoff / 2, 0.55, "departure → handoff", ha="center",
            fontsize=10, color=BLUE)

    ax.plot([handoff, vret], [0.06, 0.06], color=GREEN, lw=3,
            solid_capstyle="round", zorder=3)
    ax.scatter([vret], [0.06], s=38, color=GREEN, zorder=4)
    ax.text((handoff + vret) / 2, -0.36, "return to base", ha="center",
            fontsize=10, color=GREEN)

    ax.annotate("", xy=(recv, 2.28), xytext=(handoff, 2.28),
                arrowprops=dict(arrowstyle="<->", lw=1.8, color=RED))
    ax.plot([handoff, handoff], [1.18, 2.28], color=RED, lw=0.7, ls=":")
    ax.plot([recv, recv], [1.18, 2.28], color=RED, lw=0.7, ls=":")
    ax.text((handoff + recv) / 2, 2.42,
            f"effective slack = {slack:.0f} min   (receiver closing binds)",
            ha="center", fontsize=11, color=RED, fontweight="bold")

    for x1, x2, y, lab in [
        (handoff, donor, -0.78, f"donor margin {donor - handoff:.0f}"),
        (vret, vend, -0.78, f"return margin {vend - vret:.0f}"),
    ]:
        ax.annotate("", xy=(x2, y), xytext=(x1, y),
                    arrowprops=dict(arrowstyle="<->", lw=0.9, color=GREY))
        ax.text((x1 + x2) / 2, y - 0.12, lab, ha="center", va="top",
                fontsize=9, color=MUTED)

    save(fig, "figure2_slack_definition.pdf")


# --------------------------------------------------------------- Figure 3
def figure3_objective_isolation() -> None:
    rows = [r for r in read_csv(RUNS / "2026-12-02_e7_baseline30" / "results.csv")
            if r["scenario"] not in ("S8", "S9")]
    paired = defaultdict(dict)
    for r in rows:
        if r["algo"] in ("SafeSlack", "DistanceMin"):
            paired[(r["scenario"], r["seed"])][r["algo"]] = r
    keys = sorted(k for k, v in paired.items() if len(v) == 2)
    assert len(keys) == 240

    specs = [
        ("min_slack_eff", "Δ minimum effective slack (min)", BLUE),
        ("frozen_15", "Δ frozen retention after +15 min (units)", GREEN),
    ]
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.0))

    for ax, (metric, xlabel, color) in zip(axes, specs):
        d = np.array([float(paired[k]["SafeSlack"][metric]) -
                      float(paired[k]["DistanceMin"][metric]) for k in keys])
        ax.hist(d, bins=28, color=color, alpha=0.82,
                edgecolor="white", linewidth=0.5)
        mean = d.mean()
        # Same procedure as the text: 10,000 paired bootstrap resamples, fixed seed,
        # percentile interval. Keeps the figure and the reported CI identical.
        rng = np.random.default_rng(0)
        boot = np.array([rng.choice(d, size=len(d), replace=True).mean()
                         for _ in range(10000)])
        lo, hi = np.percentile(boot, [2.5, 97.5])
        ci = (lo, hi)
        ax.axvline(0, color=INK, lw=1.1, zorder=3)
        ax.axvline(mean, color=ORANGE, lw=1.8, zorder=4)
        ax.axvline(ci[0], color=ORANGE, lw=1.0, ls=":", zorder=4)
        ax.axvline(ci[1], color=ORANGE, lw=1.0, ls=":", zorder=4)
        ax.set_xlabel(xlabel)
        ax.set_ylabel("Paired instances")
        ax.set_title(f"Mean {mean:.1f}  (95% CI {ci[0]:.1f}, {ci[1]:.1f})",
                     fontsize=11, pad=8)
        ax.grid(axis="y", alpha=0.5)
        ax.grid(axis="x", alpha=0)
        ax.text(0.98, 0.96, "SafeSlack − DistanceMin", transform=ax.transAxes,
                ha="right", va="top", fontsize=9.5, color=MUTED,
                bbox=dict(boxstyle="round,pad=0.2", facecolor="white",
                          edgecolor=GRID, alpha=0.9))

    fig.suptitle("Objective isolation under a common feasible region  (N = 240)",
                 fontsize=13, fontweight="bold", y=1.03)
    fig.tight_layout()
    save(fig, "figure3_objective_isolation.pdf")


# --------------------------------------------------------------- Figure 4
def figure4_hong_kong() -> None:
    scene = json.loads((REPO / "web" / "assets" / "hk_scene.json").read_text(encoding="utf-8"))
    fig, ax = plt.subplots(figsize=(8.2, 5.6))

    style = {"primary": (MUTED, 1.0), "secondary": (GREY, 0.75),
             "tertiary": (GREY, 0.55), "trunk": (INK, 1.2),
             "residential": (GRID, 0.5), "unclassified": (GRID, 0.5),
             "service": (GRID, 0.4)}
    for road in scene["roads"]:
        pts = road.get("pts") or []
        if len(pts) < 2:
            continue
        col, lw = style.get(road.get("hw", ""), (GRID, 0.5))
        ax.plot([p[1] for p in pts], [p[0] for p in pts],
                color=col, lw=lw, solid_capstyle="round", zorder=1)

    donors = scene["donors"]
    recvs = scene["receivers"]
    base = scene["base"]

    for d in donors[:5]:
        target = min(recvs, key=lambda r: (r["xy"][0] - d["xy"][0])**2 +
                     (r["xy"][1] - d["xy"][1])**2)
        ax.annotate("", xy=(target["xy"][1], target["xy"][0]),
                    xytext=(d["xy"][1], d["xy"][0]),
                    arrowprops=dict(arrowstyle="-|>", color=BLUE, lw=1.4,
                                    alpha=0.85, shrinkA=4, shrinkB=4), zorder=3)

    ax.scatter([d["xy"][1] for d in donors], [d["xy"][0] for d in donors],
               s=70, marker="s", color=BLUE, edgecolor="white", linewidth=1,
               label="Donors", zorder=5)
    ax.scatter([r["xy"][1] for r in recvs], [r["xy"][0] for r in recvs],
               s=80, marker="^", color=RED, edgecolor="white", linewidth=1,
               label="Receivers", zorder=5)
    ax.scatter([base[1]], [base[0]], s=180, marker="*", color=ORANGE,
               edgecolor=INK, linewidth=0.6, label="Base", zorder=6)

    from matplotlib.ticker import ScalarFormatter
    fmt = ScalarFormatter(useOffset=False)
    fmt.set_powerlimits((-5, 5))
    ax.xaxis.set_major_formatter(fmt)
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.set_title("Directed Hong Kong road-network instance",
                 fontsize=13, fontweight="bold", loc="left", pad=10)
    ax.legend(loc="upper left", frameon=True, framealpha=0.95,
              edgecolor=GRID, fontsize=10)
    ax.grid(alpha=0.15)
    ax.set_aspect(1 / np.cos(np.deg2rad(22.28)), adjustable="box")
    save(fig, "figure4_hong_kong.pdf")


# --------------------------------------------------------------- Figure 5
def figure5_boundary_sensitivity() -> None:
    r1 = [r for r in read_csv(RUNS / "2026-12-01_e1_window" / "results.csv")
          if r["scenario"] not in ("S8", "S9")]
    wg = defaultdict(list)
    for r in r1:
        wg[(float(r["window_scale"]), r["algo"])].append(float(r["delivered"]))
    windows = [0.7, 1.0, 1.3]

    r8 = [r for r in read_csv(RUNS / "2026-12-01_e8_binding" / "results.csv")
          if r["scenario"] not in ("S8", "S9")]
    eg = defaultdict(list)
    for r in r8:
        eg[(r["param"], r["algo"])].append((float(r["delivered"]), float(r["min_slack_eff"])))
    borders = ["(400, 400)", "(100, 110)", "(80, 90)"]
    xb = np.arange(3)

    fig, axes = plt.subplots(1, 3, figsize=(12.5, 3.9))

    ax = axes[0]
    for algo, col, mk in [("EDF", GREY, "o"), ("SafeSlack", BLUE, "s"),
                          ("SafeSlack-R", ORANGE, "^")]:
        y = [np.mean(wg[(w, algo)]) for w in windows]
        ax.plot(windows, y, marker=mk, color=col, lw=2, ms=7, label=algo)
    ax.set_xticks(windows)
    ax.set_xlabel("Window scale")
    ax.set_ylabel("Delivered quantity (units)")
    ax.set_title("(a)  E1 window sensitivity", loc="left", fontsize=11, fontweight="bold")
    ax.legend(frameon=False, fontsize=9.5)

    ax = axes[1]
    for algo, col, mk in [("EDF", GREY, "o"), ("SafeSlack", BLUE, "s")]:
        y = [np.mean([v[0] for v in eg[(b, algo)]]) for b in borders]
        ax.plot(xb, y, marker=mk, color=col, lw=2, ms=7, label=algo)
    ax.set_xticks(xb, ["wide", "tight", "tighter"])
    ax.set_xlabel("Receiver / vehicle closing")
    ax.set_ylabel("Delivered quantity (units)")
    ax.set_title("(b)  E8 throughput", loc="left", fontsize=11, fontweight="bold")
    ax.legend(frameon=False, fontsize=9.5)

    ax = axes[2]
    for algo, col, mk in [("EDF", GREY, "o"), ("Nearest", GREEN, "^"),
                          ("SafeSlack", BLUE, "s")]:
        y = [np.mean([v[1] for v in eg[(b, algo)]]) for b in borders]
        ax.plot(xb, y, marker=mk, color=col, lw=2, ms=7, label=algo)
    ax.set_xticks(xb, ["wide", "tight", "tighter"])
    ax.set_xlabel("Receiver / vehicle closing")
    ax.set_ylabel("Minimum effective slack (min)")
    ax.set_title("(c)  E8 effective slack", loc="left", fontsize=11, fontweight="bold")
    ax.legend(frameon=False, fontsize=9.5, loc="upper right")
    ax.text(0.03, 0.93, "tight boundaries compress all margins",
            transform=ax.transAxes, va="top", fontsize=9, color=RED)

    fig.suptitle("Boundary sensitivity: throughput and resilience shown separately",
                 fontsize=13, fontweight="bold", y=1.04)
    fig.tight_layout()
    save(fig, "figure5_boundary_sensitivity.pdf")


if __name__ == "__main__":
    print("Generating SCI figures from experiment data...")
    figure1_architecture()
    figure2_slack_definition()
    figure3_objective_isolation()
    figure4_hong_kong()
    figure5_boundary_sensitivity()
    print("Done.")
