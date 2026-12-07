"""Generate data-driven SCI figures with local OriginLab Origin.

Run from repository root:
    C:\\Users\\33092\\dsh_origin_plugin\\.venv\\Scripts\\python.exe ^
        paper/paper/batch02/figures/scripts/make_figures_origin.py

Uses originpro high-level COM interface (NOT raw win32com Origin.Application,
which silently fails). All numbers come from experiment CSVs.
"""
from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

import numpy as np
import originpro as op

import sys
sys_path = Path("C:/Users/33092/dsh_origin_plugin")
if str(sys_path) not in sys.path:
    sys.path.insert(0, str(sys_path))
import origin_edit as oe

PALETTE = [(33, 102, 172), (178, 24, 43), (77, 146, 33), (224, 130, 20)]

def style_plots(gl, kinds=None):
    plist = gl.plot_list() or []
    for i, pl in enumerate(plist):
        pl.color = PALETTE[i % len(PALETTE)]
        if kinds:
            pl.symbol_kind = kinds[i % len(kinds)]
            pl.symbol_size = 5

ROOT = Path(__file__).resolve().parents[5]
FIG = Path(__file__).resolve().parents[1]
RUNS = ROOT / "experiments" / "runs"


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def export(gp, filename: str) -> None:
    out = FIG / filename
    gp.save_fig(str(out))
    print(f"  Origin wrote {out.name} ({out.stat().st_size} bytes)")


def figure3_objective_isolation():
    rows = [r for r in read_csv(RUNS / "2026-12-02_e7_baseline30" / "results.csv")
            if r["scenario"] not in ("S8", "S9")]
    paired = defaultdict(dict)
    for r in rows:
        if r["algo"] in ("SafeSlack", "DistanceMin"):
            paired[(r["scenario"], r["seed"])][r["algo"]] = r
    keys = sorted(k for k, v in paired.items() if len(v) == 2)

    for metric, axis, fname in [
        ("min_slack_eff", "Delta min effective slack (min)", "figure3a_slack_origin.pdf"),
        ("frozen_15", "Delta frozen retention +15 min (units)", "figure3b_frozen_origin.pdf"),
    ]:
        d = np.array([float(paired[k]["SafeSlack"][metric]) -
                      float(paired[k]["DistanceMin"][metric]) for k in keys])
        hist, edges = np.histogram(d, bins=30)
        centers = (edges[:-1] + edges[1:]) / 2

        ws = op.new_sheet("w", f"E7_{metric}")
        ws.from_list(0, list(centers), lname="bin_center")
        ws.from_list(1, list(hist), lname="count")

        gp = op.new_graph(lname=f"Fig3_{metric}")
        gl = gp[0]
        gl.add_plot(ws, 1, 0, type="c")
        gl.rescale()
        style_plots(gl)
        oe.set_axis_title_checked(gl, "x", axis, po=op)
        oe.set_axis_title_checked(gl, "y", "Instance count", po=op)
        try: gl.obj.Title.Text = f"Paired difference (N = {len(d)})"
        except Exception: pass
        export(gp, fname)


def figure5_boundary_sensitivity():
    r1 = [r for r in read_csv(RUNS / "2026-12-01_e1_window" / "results.csv")
          if r["scenario"] not in ("S8", "S9")]
    wg = defaultdict(list)
    for r in r1:
        wg[(float(r["window_scale"]), r["algo"])].append(float(r["delivered"]))
    windows = [0.7, 1.0, 1.3]

    ws = op.new_sheet("w", "E1_window")
    ws.from_list(0, windows, lname="window_scale")
    for c, algo in enumerate(["EDF", "SafeSlack", "SafeSlack-R"], start=1):
        ws.from_list(c, [float(np.mean(wg[(w, algo)])) for w in windows], lname=algo)

    gp = op.new_graph(lname="Fig5a_E1")
    gl = gp[0]
    for c in (1, 2, 3):
        gl.add_plot(ws, c, 0, type="l")
    gl.rescale()
    style_plots(gl, kinds=[8, 1, 2])
    oe.set_axis_title_checked(gl, "x", "Window scale", po=op)
    oe.set_axis_title_checked(gl, "y", "Delivered quantity (units)", po=op)
    try: gl.obj.Title.Text = "E1 window sensitivity"
    except Exception: pass
    export(gp, "figure5a_window_origin.pdf")

    r8 = [r for r in read_csv(RUNS / "2026-12-01_e8_binding" / "results.csv")
          if r["scenario"] not in ("S8", "S9")]
    eg = defaultdict(list)
    for r in r8:
        eg[(r["param"], r["algo"])].append((float(r["delivered"]), float(r["min_slack_eff"])))
    borders = ["(400, 400)", "(100, 110)", "(80, 90)"]
    idx = [1, 2, 3]

    for metric, mi, ylabel, fname in [
        ("delivered", 0, "Delivered quantity (units)", "figure5b_boundary_origin.pdf"),
        ("slack", 1, "Minimum effective slack (min)", "figure5c_slack_origin.pdf"),
    ]:
        ws2 = op.new_sheet("w", f"E8_{metric}")
        ws2.from_list(0, idx, lname="boundary_index")
        for c, algo in enumerate(["EDF", "SafeSlack", "Nearest"], start=1):
            ws2.from_list(c, [float(np.mean([v[mi] for v in eg[(b, algo)]])) for b in borders],
                          lname=algo)
        gp2 = op.new_graph(lname=f"Fig5_{metric}")
        gl2 = gp2[0]
        for c in (1, 2, 3):
            gl2.add_plot(ws2, c, 0, type="l")
        gl2.rescale()
        style_plots(gl2, kinds=[8, 1, 2])
        oe.set_axis_title_checked(gl2, "x", "Boundary (1=wide, 2=tight, 3=tighter)", po=op)
        oe.set_axis_title_checked(gl2, "y", ylabel, po=op)
        try: gl2.obj.Title.Text = metric
        except Exception: pass
        export(gp2, fname)


if __name__ == "__main__":
    print("Origin path:", op.path("u") if hasattr(op, "path") else "n/a")
    figure3_objective_isolation()
    figure5_boundary_sensitivity()
    print("Origin figures done.")
