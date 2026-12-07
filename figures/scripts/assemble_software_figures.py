"""Assemble software-generated figure panels into final single-page PDFs.

Fig 1: MATLAB schematic (direct copy)
Fig 2: MATLAB schematic (direct copy)
Fig 3: Origin panel a + panel b side by side
Fig 5: Origin panels a + b + c side by side

Run: .venv/Scripts/python.exe paper/paper/batch02/figures/scripts/assemble_software_figures.py
"""
from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader, PdfWriter, Transformation

FIG = Path(__file__).resolve().parents[1]


def merge_side_by_side(inputs: list[str], output: str) -> None:
    readers = [PdfReader(str(FIG / name)) for name in inputs]
    pages = [r.pages[0] for r in readers]
    # Use the largest page height; scale all pages to that height
    height = max(float(p.mediabox.height) for p in pages)
    widths = [float(p.mediabox.width) * height / float(p.mediabox.height) for p in pages]
    total_w = sum(widths)
    # Fit to A4 landscape width (842 pt) so LaTeX width=0.94\linewidth stays legible
    target_w = 820.0
    fit = min(1.0, target_w / total_w)
    out_h = height * fit
    writer = PdfWriter()
    page = writer.add_blank_page(width=target_w, height=out_h)
    x = 0.0
    for p, w in zip(pages, widths):
        scale = (height / float(p.mediabox.height)) * fit
        tr = Transformation().scale(scale).translate(tx=x, ty=0)
        page.merge_transformed_page(p, tr)
        x += w * fit
    out = FIG / output
    with out.open("wb") as fh:
        writer.write(fh)
    print(f"  wrote {output} ({out.stat().st_size} bytes)")


def main():
    # Fig 1 and Fig 2: direct copies from MATLAB
    for src, dst in [
        ("figure1_architecture_matlab.pdf", "figure1_architecture.pdf"),
        ("figure2_slack_matlab.pdf", "figure2_slack_definition.pdf"),
    ]:
        data = (FIG / src).read_bytes()
        (FIG / dst).write_bytes(data)
        print(f"  wrote {dst} ({len(data)} bytes) [MATLAB]")

    # Fig 3: two Origin histogram panels
    merge_side_by_side(
        ["figure3a_slack_origin.pdf", "figure3b_frozen_origin.pdf"],
        "figure3_objective_isolation.pdf",
    )

    # Fig 5: three Origin line panels
    merge_side_by_side(
        ["figure5a_window_origin.pdf", "figure5b_boundary_origin.pdf",
         "figure5c_slack_origin.pdf"],
        "figure5_boundary_sensitivity.pdf",
    )

    # Fig 4: no Origin/MATLAB version produced — keep existing matplotlib OSM map
    print("  figure4_hong_kong.pdf: retained (OSM road-network map)")


if __name__ == "__main__":
    main()
